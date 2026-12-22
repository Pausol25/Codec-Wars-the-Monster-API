"""Tests for services/rle.py (from the S1 Exercise 10 tests)."""
import numpy as np
import pytest

from services.rle import RLE


@pytest.fixture
def rle():
    return RLE()


class TestRle:
    def test_groups_consecutive_values(self, rle):
        assert rle.rle([5, 5, 5, 0, 0, 7]) == [(5, 3), (0, 2), (7, 1)]

    def test_single_value(self, rle):
        assert rle.rle([4]) == [(4, 1)]

    def test_no_repetitions(self, rle):
        assert rle.rle([1, 2, 3]) == [(1, 1), (2, 1), (3, 1)]

    def test_empty_input(self, rle):
        assert rle.rle([]) == []


class TestInverseRle:
    def test_expands_pairs(self, rle):
        assert rle.inverse_rle([(5, 3), (0, 2), (7, 1)]) == [5, 5, 5, 0, 0, 7]

    def test_empty_input(self, rle):
        assert rle.inverse_rle([]) == []

    def test_round_trip(self, rle):
        data = np.random.default_rng(5).integers(0, 3, 64).tolist()
        assert rle.inverse_rle(rle.rle(data)) == data
