
"""Integration test for /battle using the real FFmpeg container."""

import io
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


@pytest.mark.skipif(
    os.environ.get("RUN_FFMPEG_INTEGRATION") != "1",
    reason="Requires the real FFmpeg container",
)
def test_battle_with_real_ffmpeg():
    pixels = np.random.default_rng(42).integers(
        0, 256, (64, 64, 3), dtype=np.uint8
    )
    image = Image.fromarray(pixels)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    response = TestClient(app).post(
        "/battle",
        files={"file": ("test.png", buffer.getvalue(), "image/png")},
        data={"target_size": 5000},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["target_size_bytes"] == 5000

    for codec in ("jpeg", "jpeg2000"):
        assert result[codec]["file_size_bytes"] > 0
        assert result[codec]["psnr_db"] > 0
        assert 0 <= result[codec]["ssim"] <= 1
        assert result[codec]["psnr_db"] is not None
        assert result[codec]["psnr_db"] > 0
        assert 0 <= result[codec]["ssim"] <= 1
        assert result[codec]["file_size_bytes"] > 0
