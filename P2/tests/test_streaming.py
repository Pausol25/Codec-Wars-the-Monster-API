"""Tests for the HLS packaging of the ladder: /video/ladder with hls, and /streams."""
import json
import os
import subprocess

import pytest

from app import main

from test_ladder import keyframes
from test_transcode import (  # noqa: F401
    client, make_clip, needs_ffmpeg, new_queue, streams, wait)

PLAYLIST = "application/vnd.apple.mpegurl"
SEGMENT = "video/mp2t"


def create_stream(data, hls=True):
    response = client.post("/video/ladder", files={"file": ("clip", data)},
                           data={"hls": str(hls).lower()})
    assert response.status_code == 202, response.text
    status = wait(response.json()["id"])
    assert status["status"] == "done", status["error"]
    return status


def get(url, content_type):
    response = client.get(url, headers={"Origin": "http://player.example"})
    assert response.status_code == 200, url
    assert response.headers["content-type"].split(";")[0] == content_type, url
    assert response.headers["access-control-allow-origin"] == "*", url
    return response


def variants(master):
    """[(attributes, playlist)] of a master playlist."""
    lines = master.splitlines()
    found = []
    for line, uri in zip(lines, lines[1:]):
        if line.startswith("#EXT-X-STREAM-INF:"):
            # CODECS has commas inside its quotes: split on the commas before a NAME=
            text = line.partition(":")[2]
            attributes, key = {}, None
            for part in text.split(","):
                if "=" in part and part.split("=")[0].isupper() and not part.startswith(" "):
                    key, _, value = part.partition("=")
                    attributes[key] = value
                else:
                    attributes[key] += "," + part
            found.append((attributes, uri))
    return found


def count_frames(path):
    # As JSON: in a .ts file, the CSV of some FFmpeg versions also lists the stream
    # again inside its "program", and the number comes out twice
    report = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v", "-count_packets",
        "-show_entries", "stream=nb_read_packets", "-of", "json", str(path)]))
    return int(report["streams"][0]["nb_read_packets"])


def segments(playlist):
    """[(duration, name)] of a media playlist."""
    lines = playlist.splitlines()
    return [(float(line[len("#EXTINF:"):].rstrip(",")), uri)
            for line, uri in zip(lines, lines[1:]) if line.startswith("#EXTINF:")]


@needs_ffmpeg
def test_hls_ladder(real_worker, tmp_path):
    data = make_clip(tmp_path / "in.mp4", "-f", "lavfi", "-i", "sine", "-pix_fmt", "yuv420p",
                     "-shortest", source="testsrc2", size="1280x720", rate=24, seconds=5)
    status = create_stream(data)
    report = client.get(status["result_url"]).json()
    assert report["hls"] == {"master": "hls/master.m3u8", "segment_seconds": 2}
    renditions = report["renditions"]
    assert status["stream_url"] == f"/streams/{status['id']}/master.m3u8"

    master = get(status["stream_url"], PLAYLIST).text
    found = variants(master)
    assert [uri for _, uri in found] == ["720p/index.m3u8", "480p/index.m3u8", "360p/index.m3u8"]
    for (attributes, _), rendition in zip(found, renditions):
        assert attributes["RESOLUTION"] == f"{rendition['width']}x{rendition['height']}"
        assert attributes["CODECS"].startswith('"avc1.') and "mp4a.40.2" in attributes["CODECS"]
    bandwidths = [int(attributes["BANDWIDTH"]) for attributes, _ in found]
    assert bandwidths == sorted(bandwidths, reverse=True)

    timelines = []
    for (_, uri), rendition in zip(found, renditions):
        playlist = get(f"/streams/{status['id']}/{uri}", PLAYLIST).text
        assert "#EXT-X-PLAYLIST-TYPE:VOD" in playlist and "#EXT-X-ENDLIST" in playlist
        assert "#EXT-X-INDEPENDENT-SEGMENTS" in playlist
        parts = segments(playlist)
        assert [round(duration, 3) for duration, _ in parts] == [2, 2, 1], uri
        timelines.append([duration for duration, _ in parts])

        frames = 0
        folder = uri.rpartition("/")[0]
        for number, (_, name) in enumerate(parts):
            path = tmp_path / f"{rendition['name']}_{number}.ts"
            path.write_bytes(get(f"/streams/{status['id']}/{folder}/{name}", SEGMENT).content)
            video, audio = streams(path)["streams"]
            assert (video["codec_name"], audio["codec_name"]) == ("h264", "aac")
            assert (video["width"], video["height"]) == (rendition["width"], rendition["height"])
            # A player can start at any segment, or change quality there
            assert keyframes(path)[0] == 0, name
            frames += count_frames(path)
        assert frames == 120  # no frame lost or repeated
    # Cut at the same moments, so the player can change between them
    assert timelines[0] == timelines[1] == timelines[2]


@needs_ffmpeg
def test_hls_without_audio(real_worker, tmp_path):
    status = create_stream(make_clip(tmp_path / "in.mp4", "-pix_fmt", "yuv420p",
                                     size="640x360", rate=10, seconds=3))
    master = get(status["stream_url"], PLAYLIST).text
    [(attributes, uri)] = variants(master)
    assert "mp4a" not in attributes["CODECS"]
    playlist = get(f"/streams/{status['id']}/{uri}", PLAYLIST).text
    name = segments(playlist)[0][1]
    path = tmp_path / "segment.ts"
    path.write_bytes(get(f"/streams/{status['id']}/360p/{name}", SEGMENT).content)
    assert [s["codec_type"] for s in streams(path)["streams"]] == ["video"]


@needs_ffmpeg
def test_without_hls_there_is_no_stream(real_worker, tmp_path):
    status = create_stream(make_clip(tmp_path / "in.mp4", size="64x64"), hls=False)
    assert status["stream_url"] is None
    assert "hls" not in client.get(status["result_url"]).json()
    assert client.get(f"/streams/{status['id']}/master.m3u8").status_code == 404


@needs_ffmpeg
def test_only_the_stream_files_can_be_read(real_worker, tmp_path):
    job_id = create_stream(make_clip(tmp_path / "in.mp4", size="64x64"))["id"]
    # A playlist outside the hls folder: the extension is right, but the place is not
    folder = main.job_queue.get(job_id).folder
    with open(os.path.join(folder, "outside.m3u8"), "w") as f:
        f.write("#EXTM3U\n")
    assert client.get(f"/streams/{job_id}/master.m3u8").status_code == 200
    for path in ("../input", "..%2Finput", "..%2Fladder.json", "../64p.mp4", "64p",
                 "64p/../../input", "%2E%2E/progress.txt", "nope.m3u8", "64p/segment_999.ts",
                 "..%5Cinput", "/etc/passwd.ts", "..%2Foutside.m3u8", "..%5Coutside.m3u8",
                 "64p%2F..%2F..%2Foutside.m3u8"):
        assert client.get(f"/streams/{job_id}/{path}").status_code == 404, path
    assert client.get("/streams/nope/master.m3u8").status_code == 404


def test_browser_players_may_ask_first():
    # Before reading with Range, a browser asks with OPTIONS if it is allowed
    response = client.options("/streams/any/master.m3u8", headers={
        "Origin": "http://player.example", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "range"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"
    assert "range" in response.headers["access-control-allow-headers"].lower()


@pytest.mark.parametrize("value", ["maybe", "2"])
def test_hls_must_be_a_boolean(value):
    response = client.post("/video/ladder", files={"file": ("clip", b"x")}, data={"hls": value})
    assert response.status_code == 422


def test_player_page():
    response = client.get("/player")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    page = response.text
    # A fixed version of hls.js, which the browser checks before running it
    assert 'src="https://cdn.jsdelivr.net/npm/hls.js@1.7.5/dist/hls.min.js"' in page
    assert 'integrity="sha384-' in page
    # It builds the same URL that /jobs gives in stream_url
    assert "`/streams/${text}/master.m3u8`" in page

