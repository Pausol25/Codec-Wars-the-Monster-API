"""Tests for services/zigzag.py (from the S1 Exercise 10 tests)."""
import numpy as np
import pytest

from services.zigzag import ZigZag


@pytest.fixture
def zz():
    return ZigZag()


@pytest.fixture
def matrix_1_to_64():
    return [[r * 8 + c + 1 for c in range(8)] for r in range(8)]


# Expected zigzag order of a 1..64 matrix (standard JPEG scan order)
ZIGZAG_1_TO_64 = [
    1, 2, 9, 17, 10, 3, 4, 11, 18, 25, 33, 26, 19, 12, 5, 6,
    13, 20, 27, 34, 41, 49, 42, 35, 28, 21, 14, 7, 8, 15, 22, 29,
    36, 43, 50, 57, 58, 51, 44, 37, 30, 23, 16, 24, 31, 38, 45, 52,
    59, 60, 53, 46, 39, 32, 40, 47, 54, 61, 62, 55, 48, 56, 63, 64,
]


class TestZigzag:
    def test_known_order(self, zz, matrix_1_to_64):
        assert zz.zigzag(matrix_1_to_64) == ZIGZAG_1_TO_64

    def test_works_with_numpy_array(self, zz, matrix_1_to_64):
        assert zz.zigzag(np.array(matrix_1_to_64)) == ZIGZAG_1_TO_64

    def test_visits_every_cell_once(self, zz, matrix_1_to_64):
        assert sorted(zz.zigzag(matrix_1_to_64)) == list(range(1, 65))


class TestInverseZigzag:
    def test_known_order(self, zz, matrix_1_to_64):
        assert zz.inverse_zigzag(ZIGZAG_1_TO_64) == matrix_1_to_64

    def test_round_trip(self, zz):
        m = np.random.default_rng(0).integers(-50, 50, (8, 8))
        assert np.array_equal(zz.inverse_zigzag(zz.zigzag(m)), m)
