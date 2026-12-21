"""Tests for services/dwt.py (from the S1 Exercise 10 tests)."""
import numpy as np
import pytest

from services.dwt import DWT


@pytest.fixture
def dwt():
    return DWT()


class TestSubbands:
    # Replaces the S1 show_subbands test: the plot was removed,
    # only the calculation of the four subbands stays.
    def test_returns_four_half_size_bands(self, dwt):
        bands = dwt.subbands(np.zeros((16, 32)))
        assert len(bands) == 4
        assert all(b.shape == (8, 16) for b in bands)

    def test_are_not_quantized(self, dwt):
        image = np.random.default_rng(9).integers(0, 256, (8, 8))
        LL = dwt.subbands(image)[0]
        assert not np.allclose(LL, np.round(LL))  # raw floats, no rounding

    def test_encode_with_step_1_is_rounded_subbands(self, dwt):
        image = np.random.default_rng(10).integers(0, 256, (8, 8))
        for raw, q in zip(dwt.subbands(image), dwt.encode(image, 1)):
            assert np.array_equal(np.round(raw), q)


class TestDwtEncode:
    def test_returns_four_half_size_bands(self, dwt):
        bands = dwt.encode(np.zeros((16, 32)), 1)
        assert len(bands) == 4
        assert all(b.shape == (8, 16) for b in bands)

    def test_flat_image_has_no_detail(self, dwt):
        LL, LH, HL, HH = dwt.encode(np.full((8, 8), 100.0), 1)
        assert np.allclose(LL, 200)  # haar 2D: 2 * mean
        assert np.all(LH == 0) and np.all(HL == 0) and np.all(HH == 0)

    def test_bigger_step_gives_smaller_coefficients(self, dwt):
        image = np.random.default_rng(7).integers(0, 256, (16, 16))
        small = dwt.encode(image, 1)[0]
        big = dwt.encode(image, 10)[0]
        assert np.abs(big).sum() < np.abs(small).sum()


class TestDwtDecode:
    def test_step_1_is_almost_lossless(self, dwt):
        image = np.random.default_rng(8).integers(0, 256, (16, 16)).astype(np.uint8)
        out = dwt.decode(dwt.encode(image, 1), 1)
        assert out.dtype == np.uint8
        assert np.max(np.abs(out.astype(int) - image)) <= 1

    def test_odd_size_image_keeps_its_shape(self, dwt):
        image = np.full((15, 9), 50, dtype=np.uint8)
        out = dwt.decode(dwt.encode(image, 1), 1, image.shape)
        assert out.shape == image.shape
        assert np.all(out == 50)

    def test_without_shape_keeps_old_behaviour(self, dwt):
        image = np.zeros((16, 16), dtype=np.uint8)
        assert dwt.decode(dwt.encode(image, 1), 1).shape == (16, 16)
