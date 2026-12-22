"""Tests for the FastAPI app in app/main.py (HTTP layer: inputs, errors, responses)."""
import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.main import app

client = TestClient(app)


def upload(image, name="test.png"):
    # multipart "file" field, like the /docs upload button sends it
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return {"file": (name, buffer.getvalue(), "image/png")}


def random_image(width=16, height=16, seed=0):
    pixels = np.random.default_rng(seed).integers(0, 256, (height, width, 3)).astype(np.uint8)
    return Image.fromarray(pixels)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# ------------------------------------------------------------ /color/rgb-to-yuv
class TestRgbToYuv:
    def test_red(self):
        response = client.post("/color/rgb-to-yuv", json={"r": 255, "g": 0, "b": 0})
        assert response.status_code == 200
        body = response.json()
        assert body["y"] == pytest.approx(0.299 * 255)
        assert body["u"] < 0 < body["v"]

    @pytest.mark.parametrize("bad", [{"r": 256, "g": 0, "b": 0},
                                     {"r": -1, "g": 0, "b": 0},
                                     {"r": 10, "g": 10},           # missing b
                                     {"r": "red", "g": 0, "b": 0}])
    def test_invalid_input_is_422(self, bad):
        assert client.post("/color/rgb-to-yuv", json=bad).status_code == 422


# ----------------------------------------------------------------- /image/resize
class TestResize:
    def test_returns_png_with_new_size(self):
        response = client.post("/image/resize", files=upload(random_image(64, 32)),
                               data={"width": 20, "height": 10})
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert Image.open(io.BytesIO(response.content)).size == (20, 10)

    @pytest.mark.parametrize("size", [{"width": 0, "height": 10},
                                      {"width": 10, "height": -5},
                                      {"width": 10, "height": 100000},
                                      {"width": 10}])
    def test_invalid_size_is_422(self, size):
        response = client.post("/image/resize", files=upload(random_image()), data=size)
        assert response.status_code == 422


    def test_oversized_upload_is_413(self):
        # A file larger than 20 MiB must be rejected before image decoding.
        oversized_file = b"\x00" * (20 * 1024 * 1024 + 1)

        files = {"file": ("large.png", oversized_file, "image/png")}
        response = client.post(
            "/image/resize",
            files=files,
            data={"width": 32, "height": 32},
        )

        assert response.status_code == 413
        assert response.json()["detail"] == "Image file is too large (maximum 20 MiB)"

    def test_too_large_video_is_413(self, monkeypatch):
        monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
        response = client.post("/video/info", files={"file": ("clip.mp4", b"12345")})
        assert response.status_code == 413
        assert response.json()["detail"] == "Video file is too large (maximum 20 MiB)"


    def test_not_an_image_is_400(self):
        files = {"file": ("notes.txt", b"hello", "text/plain")}
        response = client.post("/image/resize", files=files, data={"width": 5, "height": 5})
        assert response.status_code == 400

    def test_missing_file_is_422(self):
        response = client.post("/image/resize", data={"width": 5, "height": 5})
        assert response.status_code == 422


# ----------------------------------------------------------------- /image/chroma
class TestChroma:
    @pytest.mark.parametrize("mode", ["4:4:4", "4:2:2", "4:2:0"])
    def test_returns_png_same_size(self, mode):
        response = client.post("/image/chroma", files=upload(random_image(15, 9)),
                               data={"mode": mode})
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert Image.open(io.BytesIO(response.content)).size == (15, 9)

    def test_unknown_mode_is_422(self):
        response = client.post("/image/chroma", files=upload(random_image()),
                               data={"mode": "4:1:1"})
        assert response.status_code == 422

    def test_transparent_png_becomes_white(self):
        response = client.post("/image/chroma", files=upload(Image.new("RGBA", (8, 8))),
                               data={"mode": "4:2:0"})
        assert response.status_code == 200
        out = Image.open(io.BytesIO(response.content))
        assert out.getpixel((4, 4)) == (255, 255, 255)


# ------------------------------------------------------------------ /jpeg/encode
class TestJpegEncode:
    def test_returns_size_and_psnr(self):
        response = client.post("/jpeg/encode", files=upload(random_image(24, 16)),
                               data={"quality": 50})
        assert response.status_code == 200
        body = response.json()
        assert body["width"] == 24 and body["height"] == 16 and body["quality"] == 50
        assert body["blocks"] == 6
        assert body["rle_pairs"] > 0
        assert body["psnr_db"] > 0

    def test_identical_image_gives_null_psnr(self):
        flat = Image.new("L", (8, 8), 128)  # encodes and decodes back exactly
        response = client.post("/jpeg/encode", files=upload(flat), data={"quality": 50})
        assert response.status_code == 200
        assert response.json()["psnr_db"] is None

    @pytest.mark.parametrize("quality", [0, 101, "high"])
    def test_invalid_quality_is_422(self, quality):
        response = client.post("/jpeg/encode", files=upload(random_image()),
                               data={"quality": quality})
        assert response.status_code == 422

    def test_not_an_image_is_400(self):
        files = {"file": ("x.png", b"\x89PNG broken", "image/png")}
        response = client.post("/jpeg/encode", files=files, data={"quality": 50})
        assert response.status_code == 400


# ---------------------------------------------- /ffmpeg/* (FFmpeg container)
# `worker` / `failing_worker` (conftest.py) play the FFmpeg container.
class TestFFmpegResize:
    def test_returns_png_with_new_size(self, worker):
        response = client.post("/ffmpeg/resize", files=upload(random_image(64, 32)),
                               data={"width": 20, "height": 10})
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert Image.open(io.BytesIO(response.content)).size == (20, 10)

    def test_invalid_size_is_422(self):
        response = client.post("/ffmpeg/resize", files=upload(random_image()),
                               data={"width": 0, "height": 10})
        assert response.status_code == 422

    def test_not_an_image_is_400(self):
        files = {"file": ("notes.txt", b"hello", "text/plain")}
        response = client.post("/ffmpeg/resize", files=files, data={"width": 5, "height": 5})
        assert response.status_code == 400

    def test_no_ffmpeg_container_is_504(self, data_dir, monkeypatch):
        monkeypatch.setenv("FFMPEG_TIMEOUT", "0.3")  # nobody processes the job
        response = client.post("/ffmpeg/resize", files=upload(random_image()),
                               data={"width": 5, "height": 5})
        assert response.status_code == 504

    def test_ffmpeg_failure_is_502(self, failing_worker):
        response = client.post("/ffmpeg/resize", files=upload(random_image()),
                               data={"width": 5, "height": 5})
        assert response.status_code == 502
        assert "Invalid data found" in response.json()["detail"]


class TestFFmpegJpeg:
    def test_returns_size_and_psnr(self, worker):
        response = client.post("/ffmpeg/jpeg", files=upload(random_image(24, 16)),
                               data={"quality": 10})
        assert response.status_code == 200
        body = response.json()
        assert body["width"] == 24 and body["height"] == 16
        assert body["quality"] == 10 and body["gray"] is False
        assert body["file_size_bytes"] > 0 and body["psnr_db"] > 0

    def test_gray_option(self, worker):
        response = client.post("/ffmpeg/jpeg", files=upload(random_image()),
                               data={"quality": 10, "gray": "true"})
        assert response.status_code == 200 and response.json()["gray"] is True

    @pytest.mark.parametrize("quality", [1, 32, "best"])
    def test_invalid_quality_is_422(self, quality):
        response = client.post("/ffmpeg/jpeg", files=upload(random_image()),
                               data={"quality": quality})
        assert response.status_code == 422


    # ---------------------------------------------------------------------- /battle
class TestBattle:
    def test_returns_comparison(self, monkeypatch):
        # Mock the comparison to test the API without running FFmpeg.
        from services import battle

        def fake_battle(image, target_size):
            return {
                "target_size_bytes": target_size,
                "jpeg": {
                    "file_size_bytes": 48000,
                    "psnr_db": 35.5,
                    "ssim": 0.92,
                },
                "jpeg2000": {
                    "file_size_bytes": 49500,
                    "psnr_db": 37.2,
                    "ssim": 0.95,
                },
            }

        monkeypatch.setattr(battle, "battle", fake_battle)

        response = client.post(
            "/battle",
            files=upload(random_image()),
            data={"target_size": 50000},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["target_size_bytes"] == 50000
        assert body["jpeg"]["file_size_bytes"] == 48000
        assert body["jpeg"]["psnr_db"] == 35.5
        assert body["jpeg2000"]["ssim"] == 0.95

    @pytest.mark.parametrize("target_size", [0, 500, 10000001, "abc"])
    def test_invalid_target_size_is_422(self, target_size):
        response = client.post(
            "/battle",
            files=upload(random_image()),
            data={"target_size": target_size},
        )
        assert response.status_code == 422

    def test_missing_file_is_422(self):
        response = client.post("/battle", data={"target_size": 50000})
        assert response.status_code == 422

    def test_not_an_image_is_400(self):
        files = {"file": ("notes.txt", b"hello", "text/plain")}
        response = client.post(
            "/battle",
            files=files,
            data={"target_size": 50000},
        )
        assert response.status_code == 400

    def test_image_too_small_is_400(self):
        response = client.post(
            "/battle",
            files=upload(random_image(2, 2)),
            data={"target_size": 50000},
        )
        assert response.status_code == 400
