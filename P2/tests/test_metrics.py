"""Tests for services/metrics.py (from the S1 Exercise 10 tests of main.py)."""
import numpy as np
import pytest

from services.metrics import psnr_value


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
