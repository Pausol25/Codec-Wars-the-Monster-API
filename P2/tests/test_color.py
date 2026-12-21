"""Tests for services/color.py (from the S1 Exercise 10 tests)."""
import pytest

from services.color import ColorTranslator


@pytest.fixture
def translator():
    return ColorTranslator()


class TestRgbToYuv:
    def test_black_is_zero(self, translator):
        assert translator.rgb_to_yuv(0, 0, 0) == (0, 0, 0)

    def test_white_has_full_luma_and_no_chroma(self, translator):
        y, u, v = translator.rgb_to_yuv(255, 255, 255)
        assert y == pytest.approx(255, abs=1e-6)
        # The BT.601 U coefficients are rounded (-0.14713 - 0.28886 + 0.436 =
        # 0.00001), so white gives U = 0.00255, not exactly 0. Tolerance 0.01.
        assert u == pytest.approx(0, abs=0.01)
        assert v == pytest.approx(0, abs=0.01)

    def test_pure_red_bt601(self, translator):
        y, u, v = translator.rgb_to_yuv(255, 0, 0)
        assert y == pytest.approx(0.299 * 255)
        assert u < 0 < v  # red: negative U, positive V


class TestYuvToRgb:
    def test_grey_stays_grey(self, translator):
        assert translator.yuv_to_rgb(100, 0, 0) == (100, 100, 100)

    @pytest.mark.parametrize("rgb", [(0, 0, 0), (255, 255, 255), (12, 200, 99), (255, 0, 128)])
    def test_round_trip_is_close(self, translator, rgb):
        back = translator.yuv_to_rgb(*translator.rgb_to_yuv(*rgb))
        assert back == pytest.approx(rgb, abs=0.05)
