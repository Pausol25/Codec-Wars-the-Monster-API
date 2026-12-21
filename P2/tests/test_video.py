import json
import shutil
import subprocess

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from services import ffmpeg

client = TestClient(main.app)


def upload(data):
    return client.post("/video/info", files={"file": ("clip.mp4", data, "video/mp4")})


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_video_info(real_worker, tmp_path):
    clip = tmp_path / "clip.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=64x48:rate=25",
        "-t", "1", "-c:v", "mpeg4", str(clip),
    ], check=True)
    response = upload(clip.read_bytes())
    assert response.status_code == 200, response.text
    info = response.json()
    assert info["codec"] == "mpeg4"
    assert info["profile"]
    assert (info["width"], info["height"]) == (64, 48)
    assert info["pixel_format"] == "yuv420p"
    assert info["fps"] == 25
    assert info["duration"] == pytest.approx(1)
    assert info["bitrate"] > 0
    assert upload(b"invalid video").status_code == 400


def test_upload_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/info").status_code == 422
    assert upload(b"").status_code == 400
    assert upload(b"12345").status_code == 413


@pytest.mark.parametrize("report, status", [
    (b'{"streams":[]}', 400),
    (b'{"streams":[{}],"format":{"format_name":"png_pipe"}}', 400),
    (b'invalid JSON', 502),
])
def test_probe_errors(monkeypatch, report, status):
    monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: report)
    assert upload(b"clip").status_code == status


def test_missing_metadata(monkeypatch):
    report = b'{"streams":[{"avg_frame_rate":"0/0"}],"format":{"duration":"2.5"}}'
    monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: report)
    info = upload(b"clip").json()
    assert info["duration"] == 2.5
    assert info["fps"] is None
    assert info["bitrate"] is None


def resize(data, **dimensions):
    return client.post("/video/resize", data=dimensions,
                       files={"file": ("clip.mp4", data, "video/mp4")})


@pytest.mark.parametrize("dimensions", [
    {"width": 32}, {"width": 0, "height": 24}, {"width": 32, "height": -1},
    {"width": main.MAX_SIDE + 1, "height": 24}, {"width": 32, "height": "abc"},
])
def test_resize_dimensions(dimensions):
    assert resize(b"clip", **dimensions).status_code == 422


def test_resize_upload_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert resize(b"", width=32, height=24).status_code == 400
    assert resize(b"12345", width=32, height=24).status_code == 413


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
@pytest.mark.parametrize("width,height", [(32, 24), (45, 31)])
def test_resize_video(real_worker, tmp_path, width, height):
    clip = tmp_path / "source.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=64x48:rate=5",
        "-t", "1", "-c:v", "mpeg4", str(clip),
    ], check=True)
    response = resize(clip.read_bytes(), width=width, height=height)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "video/mp4"
    assert response.content[4:8] == b"ftyp"
    info = upload(response.content).json()
    assert (info["width"], info["height"]) == (width, height)
    assert info["duration"] == pytest.approx(1)
    assert resize(b"invalid", width=width, height=height).status_code == 400


def chroma(data, **fields):
    return client.post("/video/chroma", data=fields,
                       files={"file": ("clip.mp4", data, "video/mp4")})


def test_chroma_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/chroma", data={"subsampling": "4:2:0"}).status_code == 422
    assert chroma(b"clip").status_code == 422
    assert chroma(b"clip", subsampling="4:1:1").status_code == 422
    assert chroma(b"", subsampling="4:2:0").status_code == 400
    assert chroma(b"12345", subsampling="4:2:0").status_code == 413


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_chroma_conversion(real_worker, tmp_path):
    clip = tmp_path / "source.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=63x47:rate=5",
        "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv444p", str(clip),
    ], check=True)
    for mode, expected in [("4:4:4", "yuv444p"), ("4:2:2", "yuv422p"), ("4:2:0", "yuv420p")]:
        response = chroma(clip.read_bytes(), subsampling=mode)
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "video/mp4"
        assert response.content[4:8] == b"ftyp"
        info = upload(response.content).json()
        assert info["codec"] == "h264"
        assert info["pixel_format"] == expected
        assert (info["width"], info["height"]) == (64, 48)
        assert info["duration"] == pytest.approx(1)
    assert chroma(b"invalid", subsampling="4:2:2").status_code == 400


def multitrack(data):
    return client.post("/video/multitrack", files={"file": ("clip.mp4", data, "video/mp4")})


def test_multitrack_upload_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/multitrack").status_code == 422
    assert multitrack(b"").status_code == 400
    assert multitrack(b"12345").status_code == 413


@pytest.mark.parametrize("duration,bitrate", [
    ("19.9", "128000"), ("20", "32000"), ("20", None), (None, "128000"),
])
def test_multitrack_invalid_metadata(monkeypatch, duration, bitrate):
    report = json.dumps({"streams": [
        {"index": 0, "codec_type": "video", "duration": duration},
        {"index": 1, "codec_type": "audio", "bit_rate": bitrate},
    ]}).encode()
    monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: report)
    assert multitrack(b"clip").status_code == 400


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_multitrack_video(real_worker, tmp_path):
    def probe(path):
        return json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path),
        ]))["streams"]

    clip = tmp_path / "source.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=64x48:rate=25",
        "-f", "lavfi", "-i", "sine=frequency=440", "-t", "21",
        "-c:v", "mpeg4", "-c:a", "aac", "-b:a", "80k", str(clip),
    ], check=True)
    response = multitrack(clip.read_bytes())
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "video/mp4"
    output = tmp_path / "result.mp4"
    output.write_bytes(response.content)
    report = tracks(response.content)
    assert report.status_code == 200
    assert report.json() == {
        "total_tracks": 4, "video_tracks": 1, "audio_tracks": 3, "subtitle_tracks": 0,
        "tracks": [
            {"index": 0, "type": "video", "codec": "h264"},
            {"index": 1, "type": "audio", "codec": "aac"},
            {"index": 2, "type": "audio", "codec": "mp3"},
            {"index": 3, "type": "audio", "codec": "ac3"},
        ],
    }
    video, aac, mp3, ac3 = probe(output)
    assert video["codec_name"] == "h264"
    assert float(video["duration"]) == pytest.approx(20)
    assert [(s["codec_name"], s["channels"], s["channel_layout"]) for s in (aac, mp3, ac3)] == [
        ("aac", 1, "mono"), ("mp3", 2, "stereo"), ("ac3", 2, "stereo"),
    ]
    assert int(mp3["bit_rate"]) < int(probe(clip)[1]["bit_rate"])

    silent = tmp_path / "silent.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-an", "-c:v", "copy",
                    str(silent)], check=True)
    assert multitrack(silent.read_bytes()).status_code == 400
    assert multitrack(b"invalid").status_code == 400


def tracks(data):
    return client.post("/video/tracks", files={"file": ("clip.mp4", data, "video/mp4")})


def test_tracks_upload_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/tracks").status_code == 422
    assert tracks(b"").status_code == 400
    assert tracks(b"12345").status_code == 413


@pytest.mark.parametrize("report, status", [
    (b'{"streams":[]}', 400),
    (b'{"streams":[{"index":0,"codec_type":"audio"}]}', 400),
    (b'{"streams":[{"index":0,"codec_type":"video","disposition":{"attached_pic":1}}]}', 400),
    (b'{"streams":[{"index":0,"codec_type":"video"}],"format":{"format_name":"png_pipe"}}', 400),
    (b'invalid JSON', 502),
    (b'{"streams":[{}]}', 502),
])
def test_tracks_probe_errors(monkeypatch, report, status):
    monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: report)
    assert tracks(b"clip").status_code == status


def test_tracks_subtitles_and_data(monkeypatch):
    streams = [
        {"index": 0, "codec_type": "video", "codec_name": "h264"},
        {"index": 2, "codec_type": "subtitle", "codec_name": "mov_text"},
        {"index": 3, "codec_type": "data"},
    ]
    monkeypatch.setattr(ffmpeg, "run_job", lambda *a, **kw: json.dumps({"streams": streams}))
    assert tracks(b"clip").json() == {
        "total_tracks": 3, "video_tracks": 1, "audio_tracks": 0, "subtitle_tracks": 1,
        "tracks": [
            {"index": 0, "type": "video", "codec": "h264"},
            {"index": 2, "type": "subtitle", "codec": "mov_text"},
            {"index": 3, "type": "data", "codec": None},
        ],
    }


def motion_vectors(data):
    return client.post("/video/motion-vectors", files={"file": ("clip.mp4", data, "video/mp4")})


def test_motion_vectors_upload_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/motion-vectors").status_code == 422
    assert motion_vectors(b"").status_code == 400
    assert motion_vectors(b"12345").status_code == 413


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_motion_vectors(real_worker, tmp_path):
    source = tmp_path / "source.mp4"
    output = tmp_path / "overlay.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=160x96:rate=12",
        "-t", "1", "-c:v", "libx264", str(source),
    ], check=True)
    response = motion_vectors(source.read_bytes())
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "video/mp4"
    assert response.content[4:8] == b"ftyp"
    output.write_bytes(response.content)

    def grayscale(path, video_filter):
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-flags2", "+export_mvs", "-i", str(path),
            "-vf", video_filter, "-pix_fmt", "gray", "-f", "rawvideo", "-",
        ])
        return np.frombuffer(raw, dtype=np.uint8).astype(np.int16)

    # Check pixels where codecview drew vectors, allowing for H.264 compression.
    plain = grayscale(source, "null")
    reference = grayscale(source, "codecview=mv=pf+bf+bb")
    actual = grayscale(output, "null")
    mask = np.abs(reference - plain) > 40
    assert mask.any()
    assert np.abs(actual - reference)[mask].mean() < np.abs(actual - plain)[mask].mean()


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_motion_vectors_unavailable(real_worker, tmp_path):
    clip = tmp_path / "intra.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=64x48:rate=5",
        "-t", "1", "-c:v", "libx264", "-g", "1", str(clip),
    ], check=True)
    response = motion_vectors(clip.read_bytes())
    assert response.status_code == 400
    assert "No motion vectors" in response.json()["detail"]
    assert motion_vectors(b"invalid").status_code == 400


def histogram(data):
    return client.post("/video/yuv-histogram", files={"file": ("clip.mp4", data, "video/mp4")})


def test_histogram_upload_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/yuv-histogram").status_code == 422
    assert histogram(b"").status_code == 400
    assert histogram(b"12345").status_code == 413


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_yuv_histogram(real_worker, tmp_path):
    assert histogram(b"invalid").status_code == 400
    source = tmp_path / "red.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x48:r=5",
        "-t", "1", "-c:v", "libx264", str(source),
    ], check=True)
    response = histogram(source.read_bytes())
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "video/mp4"
    assert response.content[4:8] == b"ftyp"
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", "pipe:0", "-pix_fmt", "gray", "-f", "rawvideo", "-",
    ], input=response.content)
    frames = np.frombuffer(raw, np.uint8).reshape(5, 720, 832)
    # Limited-range red has one peak per plane. Each bin spans three pixels.
    for row, value in enumerate((81, 90, 240)):
        line = frames[:, row * 240 + 100, 64:]
        assert np.all(line.argmax(axis=1) // 3 == value)
        assert np.all((line > 180).sum(axis=1) == 3)


def gop(data):
    return client.post("/video/gop", files={"file": ("clip.mp4", data, "video/mp4")})


def test_gop_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/gop").status_code == 422
    assert gop(b"").status_code == 400
    assert gop(b"12345").status_code == 413


@pytest.mark.parametrize("records", [[], [{"pict_type": "I", "pkt_size": "N/A"}]])
def test_gop_unavailable(monkeypatch, records):
    raw = json.dumps({"format": {"format_name": "mp4"}, "frames": records}).encode()
    monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: raw)
    assert gop(b"clip").status_code == 400


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
@pytest.mark.parametrize("interval, bframes", [(12, 0), (48, 3)])
def test_gop(real_worker, tmp_path, interval, bframes):
    clip = tmp_path / "clip.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=128x96:rate=24",
        "-t", "4", "-c:v", "libx264", "-sc_threshold", "0", "-g", str(interval),
        "-bf", str(bframes), "-b_strategy", "0", str(clip),
    ], check=True)
    response = gop(clip.read_bytes())
    assert response.status_code == 200
    report = response.json()
    frames = report["frames"]
    assert report["total_frames"] == len(frames) == 96
    assert [f["index"] for f in frames if f["type"] == "I"] == list(range(0, 96, interval))
    reference = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "V:0", "-show_frames", "-of", "json", str(clip),
    ]))["frames"]
    assert frames == [
        {"index": i, "type": f["pict_type"], "size_bytes": int(f["pkt_size"])}
        for i, f in enumerate(reference)
    ]
    assert report["counts"] == {k: sum(f["type"] == k for f in frames) for k in "IPB"}
    assert bool(report["counts"]["B"]) == bool(bframes)


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_gop_non_video(real_worker, tmp_path):
    assert gop(b"invalid").status_code == 400
    audio = tmp_path / "audio.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=1", str(audio)], check=True)
    assert gop(audio.read_bytes()).status_code == 400
