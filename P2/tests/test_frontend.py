"""Tests for the frontend (P2 exercise 6): it must ask the API for things that exist.

The page itself runs in a browser, which these tests do not have; it was checked with
scripts/frontend_demo.py. These tests catch the API and the page drifting apart: a
renamed route, field or codec breaks the page without breaking any API test.
"""
import re
from pathlib import Path

from app import main

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
PAGE = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
OPENAPI = main.app.openapi()


def form_fields(path):
    """{name: schema} of the multipart form of a POST route."""
    body = OPENAPI["paths"][path]["post"]["requestBody"]["content"]["multipart/form-data"]
    name = body["schema"]["$ref"].rpartition("/")[2]
    return OPENAPI["components"]["schemas"][name]["properties"]


def test_the_routes_that_the_page_uses_exist():
    used = {
        "`${API}/video/convert`": "/video/convert",
        "`${API}/video/ladder`": "/video/ladder",
        "`${API}/jobs/${id}`": "/jobs/{job_id}",
        "href=\"${API}/jobs/${job.id}/files/${r.file}\"": "/jobs/{job_id}/files/{name}",
        "`${API}/player?embed=1&src=": "/player",
    }
    for code, path in used.items():
        assert code in SCRIPT, code
        assert path in OPENAPI["paths"], path
    # result_url and stream_url come from the API, with the /api of nginx in front
    assert "API + job.result_url" in SCRIPT and "API + job.stream_url" in SCRIPT


def test_the_form_fields_exist():
    sent = set(re.findall(r'form\.append\("(\w+)"', SCRIPT))
    assert sent == {"file", "codec", "bitrate_kbps", "hls"}
    assert {"file", "codec", "bitrate_kbps"} <= set(form_fields("/video/convert"))
    assert {"file", "hls"} <= set(form_fields("/video/ladder"))


def test_the_fighters_are_the_codecs_of_the_api():
    choices = re.findall(r'name="mode" value="(\w+)"', PAGE)
    api_codecs = form_fields("/video/convert")["codec"]["enum"]
    assert choices == [*api_codecs, "ladder"]
    for codec in api_codecs:  # names and playability checks in app.js
        assert re.search(rf"\b{codec}: ", SCRIPT), codec


def test_the_bitrate_slider_stays_inside_the_limits_of_the_api():
    slider = re.search(r'<input id="bitrate" type="range" min="(\d+)" max="(\d+)"', PAGE)
    limits = form_fields("/video/convert")["bitrate_kbps"]
    assert limits["minimum"] <= int(slider[1]) < int(slider[2]) <= limits["maximum"]


def test_nginx_passes_api_to_the_api_container():
    config = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    assert re.search(r"location /api/ \{\s+proxy_pass http://api:8000/;", config)
    # A smaller limit than the API's would reject big uploads with nginx's own page
    mebibytes = int(re.search(r"client_max_body_size (\d+)m;", config)[1])
    assert mebibytes * 1024 * 1024 > main.MAX_TRANSCODE_BYTES


def test_compose_starts_the_frontend():
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    service = re.search(r"\n  frontend:\n((?:    .*\n|\s*\n)+)", compose)[1]
    assert "build: ./frontend" in service and '"8080:80"' in service
    assert "- api" in service
