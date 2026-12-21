"""Tests for services/mini_jpeg.py (from the S1 Exercise 10 tests)."""
import numpy as np
import pytest
from PIL import Image

from services.dct import EncoderDecoder
from services.mini_jpeg import MiniJPEG
from services.rle import RLE
from services.zigzag import ZigZag


@pytest.fixture
def jpeg():
    return MiniJPEG()


class TestMiniJpegInit:
    def test_has_its_pipeline_steps(self, jpeg):
        assert isinstance(jpeg.codec, EncoderDecoder)
        assert isinstance(jpeg.zigzag, ZigZag)
        assert isinstance(jpeg.rle, RLE)


class TestLoadImage:
    def test_returns_2d_uint8(self, jpeg, tmp_path):
        path = tmp_path / "rgb.png"
        Image.new("RGB", (16, 8), (255, 0, 0)).save(path)
        img = jpeg.load_image(str(path))
        assert img.shape == (8, 16) and img.dtype == np.uint8

    def test_transparent_pixels_become_white(self, jpeg, tmp_path):
        path = tmp_path / "alpha.png"
        Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(path)
        assert np.all(jpeg.load_image(str(path)) == 255)


class TestEncodeImage:
    def test_one_block_per_8x8_tile(self, jpeg):
        image = np.zeros((16, 24), dtype=np.uint8)
        assert len(jpeg.encode_image(image, 50)) == 6

    def test_flat_block_is_a_single_rle_pair(self, jpeg):
        image = np.full((8, 8), 128, dtype=np.uint8)
        assert jpeg.encode_image(image, 50) == [[(0, 64)]]


class TestDecodeImage:
    def test_round_trip_high_quality(self, jpeg):
        image = np.random.default_rng(6).integers(0, 256, (16, 16)).astype(np.uint8)
        out = jpeg.decode_image(jpeg.encode_image(image, 100), image.shape, 100)
        assert out.shape == image.shape
        assert np.max(np.abs(out.astype(int) - image)) <= 2

    def test_image_not_multiple_of_8_keeps_borders(self, jpeg):
        # 10x10 image of value 200: the last 2 rows/cols must not turn black
        image = np.full((10, 10), 200, dtype=np.uint8)
        out = jpeg.decode_image(jpeg.encode_image(image, 90), image.shape, 90)
        assert np.max(np.abs(out.astype(int) - 200)) <= 2


class TestToGrayscale:
    def test_from_pillow_image(self, jpeg):
        gray = jpeg.to_grayscale(Image.new("RGB", (12, 4), (255, 255, 255)))
        assert gray.shape == (4, 12) and np.all(gray == 255)


class TestEvaluate:
    def test_reports_size_and_psnr(self, jpeg):
        image = np.random.default_rng(11).integers(0, 256, (16, 24)).astype(np.uint8)
        result = jpeg.evaluate(image, 50)
        assert result["width"] == 24 and result["height"] == 16
        assert result["blocks"] == 6
        assert result["original_values"] == 16 * 24
        assert 6 <= result["rle_pairs"] <= 16 * 24
        assert result["psnr_db"] > 0

    def test_lower_quality_is_smaller_and_worse(self, jpeg):
        image = np.random.default_rng(12).integers(0, 256, (32, 32)).astype(np.uint8)
        low, high = jpeg.evaluate(image, 10), jpeg.evaluate(image, 90)
        assert low["rle_pairs"] < high["rle_pairs"]
        assert low["psnr_db"] < high["psnr_db"]

    def test_identical_result_gives_infinite_psnr(self, jpeg):
        # flat grey 128 encodes to all zeros and decodes back exactly
        result = jpeg.evaluate(np.full((8, 8), 128, dtype=np.uint8), 50)
        assert result["mse"] == 0 and result["psnr_db"] == float("inf")
