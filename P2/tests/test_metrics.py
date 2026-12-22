"""Tests for services/metrics.py (from the S1 Exercise 10 tests of main.py)."""
import numpy as np
import pytest

from services.metrics import psnr_value, ssim_value


def test_identical_images_give_infinite_psnr():
    img = np.full((4, 4), 100, dtype=np.uint8)
    mse, psnr = psnr_value(img, img)
    assert mse == 0 and psnr == float("inf")


def test_known_mse_and_psnr():
    a = np.zeros((2, 2), dtype=np.uint8)
    b = np.full((2, 2), 10, dtype=np.uint8)
    mse, psnr = psnr_value(a, b)
    assert mse == 100
    assert psnr == pytest.approx(10 * np.log10(255 ** 2 / 100))


def test_uint8_does_not_overflow():
    # 0 - 255 in uint8 would wrap around; psnr_value must cast to float
    mse, _ = psnr_value(np.array([0], np.uint8), np.array([255], np.uint8))
    assert mse == 255 ** 2


def test_ssim_of_identical_images_is_one():
    img = np.random.default_rng(0).integers(0, 256, (6, 6, 3), dtype=np.uint8)
    # 6 px is smaller than the default window of 7, and the window must be odd: 5
    assert ssim_value(img, img) == pytest.approx(1.0)


def test_ssim_needs_three_pixels():
    img = np.zeros((2, 8, 3), dtype=np.uint8)
    with pytest.raises(ValueError, match="3x3"):
        ssim_value(img, img)
