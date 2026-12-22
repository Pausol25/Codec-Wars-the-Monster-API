"""Tests for services/chroma.py."""
import numpy as np
import pytest

from services.chroma import ChromaSubsampler
from services.color import ColorTranslator


@pytest.fixture
def sub():
    return ChromaSubsampler()


def random_rgb(height, width, seed=0):
    return np.random.default_rng(seed).integers(0, 256, (height, width, 3)).astype(np.uint8)


def chroma_planes(rgb):
    rgb = rgb.astype(float)
    return ColorTranslator().rgb_to_yuv(rgb[..., 0], rgb[..., 1], rgb[..., 2])


class TestApply:
    def test_444_keeps_the_image(self, sub):
        image = random_rgb(8, 8)
        assert np.max(np.abs(sub.apply(image, "4:4:4").astype(int) - image)) <= 1

    @pytest.mark.parametrize("mode", ["4:4:4", "4:2:2", "4:2:0"])
    def test_shape_and_type_are_kept(self, sub, mode):
        out = sub.apply(random_rgb(7, 9), mode)  # odd sizes on purpose
        assert out.shape == (7, 9, 3) and out.dtype == np.uint8

    def test_flat_colour_is_not_changed(self, sub):
        image = np.full((6, 6, 3), (30, 140, 220), dtype=np.uint8)
        for mode in ("4:2:2", "4:2:0"):
            assert np.max(np.abs(sub.apply(image, mode).astype(int) - image)) <= 1

    def test_422_shares_chroma_between_column_pairs(self, sub):
        # mid-range colours: the result never needs clipping to 0-255,
        # which would move U/V a bit (that happens with full-range random pixels)
        image = np.random.default_rng(1).integers(96, 160, (4, 8, 3)).astype(np.uint8)
        _, u, _ = chroma_planes(sub.apply(image, "4:2:2"))
        assert np.allclose(u[:, 0::2], u[:, 1::2], atol=1.5)  # rounding to uint8


class TestSubsamplePlane:
    # The averaging step alone, on one chroma plane: exact, no YUV/RGB rounding.
    def test_420_averages_2x2_groups(self, sub):
        plane = np.array([[1.0, 3.0, 10.0, 10.0],
                          [5.0, 7.0, 20.0, 30.0]])
        expected = np.array([[4.0, 4.0, 17.5, 17.5],
                             [4.0, 4.0, 17.5, 17.5]])
        assert np.array_equal(sub._subsample_plane(plane, 2, 2), expected)

    def test_422_averages_column_pairs_only(self, sub):
        plane = np.array([[0.0, 2.0, 4.0, 8.0],
                          [10.0, 10.0, 1.0, 3.0]])
        expected = np.array([[1.0, 1.0, 6.0, 6.0],
                             [10.0, 10.0, 2.0, 2.0]])
        assert np.array_equal(sub._subsample_plane(plane, 1, 2), expected)

    def test_odd_size_repeats_the_edge(self, sub):
        # 1x3: last column has no partner, it is paired with a copy of itself
        plane = np.array([[2.0, 4.0, 9.0]])
        assert np.array_equal(sub._subsample_plane(plane, 1, 2), [[3.0, 3.0, 9.0]])

    def test_luma_is_preserved(self, sub):
        image = random_rgb(8, 8, seed=3)
        y_before, _, _ = chroma_planes(image)
        y_after, _, _ = chroma_planes(sub.apply(image, "4:2:0"))
        # only clipping/rounding to 0-255 can move Y a little
        assert np.mean(np.abs(y_after - y_before)) < 5

    def test_more_subsampling_loses_more_colour(self, sub):
        image = random_rgb(16, 16, seed=4)
        err_422 = np.abs(sub.apply(image, "4:2:2").astype(int) - image).sum()
        err_420 = np.abs(sub.apply(image, "4:2:0").astype(int) - image).sum()
        assert err_420 > err_422 > 0

    def test_unknown_mode_raises(self, sub):
        with pytest.raises(ValueError):
            sub.apply(random_rgb(4, 4), "4:1:1")
