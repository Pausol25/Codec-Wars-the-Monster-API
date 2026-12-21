"""Tests for services/images.py."""
import io

import pytest
from PIL import Image

from services import images


def png_bytes(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class TestOpenImage:
    def test_reads_png_bytes(self):
        image = images.open_image(png_bytes(Image.new("RGB", (10, 6), (1, 2, 3))))
        assert image.size == (10, 6)
        assert image.getpixel((0, 0)) == (1, 2, 3)

    def test_not_an_image_raises_value_error(self):
        with pytest.raises(ValueError):
            images.open_image(b"this is not an image")

    def test_truncated_file_raises_value_error(self):
        data = png_bytes(Image.new("RGB", (64, 64)))
        with pytest.raises(ValueError):
            images.open_image(data[: len(data) // 2])


class TestToPng:
    def test_round_trip_is_lossless(self):
        image = Image.new("RGB", (5, 5), (200, 100, 50))
        back = Image.open(io.BytesIO(images.to_png(image)))
        assert back.format == "PNG"
        assert back.getpixel((2, 2)) == (200, 100, 50)

    def test_cmyk_is_converted(self):
        # PNG cannot store CMYK: to_png must convert instead of crashing
        data = images.to_png(Image.new("CMYK", (4, 4)))
        assert Image.open(io.BytesIO(data)).mode == "RGB"


class TestToRgb:
    def test_transparent_becomes_white(self):
        out = images.to_rgb(Image.new("RGBA", (3, 3), (0, 0, 0, 0)))
        assert out.mode == "RGB" and out.getpixel((1, 1)) == (255, 255, 255)

    def test_opaque_colour_is_kept(self):
        out = images.to_rgb(Image.new("RGBA", (3, 3), (10, 20, 30, 255)))
        assert out.getpixel((1, 1)) == (10, 20, 30)


class TestResize:
    def test_exact_new_size(self):
        assert images.resize(Image.new("RGB", (64, 32)), 10, 50).size == (10, 50)

    def test_flat_colour_stays_the_same(self):
        out = images.resize(Image.new("RGB", (64, 32), (10, 20, 30)), 16, 8)
        assert out.getpixel((5, 5)) == (10, 20, 30)
