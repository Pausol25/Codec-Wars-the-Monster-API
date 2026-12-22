"""Tests for services/dct.py (from the S1 Exercise 10 tests - AI generated, reviewed by us)."""
import numpy as np
import pytest

from services.dct import EncoderDecoder


@pytest.fixture
def codec():
    return EncoderDecoder()


class TestDct:
    def test_constant_block_only_has_dc(self, codec):
        coeffs = codec.dct(np.full((8, 8), 10.0))
        assert coeffs[0, 0] == pytest.approx(80.0)  # 10 * 8 with ortho norm
        coeffs[0, 0] = 0
        assert np.allclose(coeffs, 0)

    def test_energy_is_preserved(self, codec):
        block = np.random.default_rng(1).random((8, 8))
        assert np.sum(codec.dct(block) ** 2) == pytest.approx(np.sum(block ** 2))


class TestIdct:
    def test_inverts_dct(self, codec):
        block = np.random.default_rng(2).random((8, 8)) * 255
        assert np.allclose(codec.idct(codec.dct(block)), block)


class TestQuantizationTable:
    def test_quality_50_is_the_standard_table(self, codec):
        assert np.array_equal(codec.quantization_table(50), EncoderDecoder.LUMINANCE_TABLE)

    def test_quality_100_is_all_ones(self, codec):
        assert np.all(codec.quantization_table(100) == 1)

    def test_values_are_clamped_to_1_255(self, codec):
        for q in (1, 10, 90, 100):
            t = codec.quantization_table(q)
            assert t.min() >= 1 and t.max() <= 255

    def test_lower_quality_means_bigger_steps(self, codec):
        assert np.all(codec.quantization_table(10) >= codec.quantization_table(90))

    @pytest.mark.parametrize("q", [0, 101, -5])
    def test_invalid_quality_raises(self, codec, q):
        with pytest.raises(ValueError):
            codec.quantization_table(q)


class TestQuantize:
    def test_divides_and_rounds(self, codec):
        coeffs = codec.quantization_table(50) * 2.4  # -> rounds to 2
        assert np.all(codec.quantize(coeffs, 50) == 2)

    def test_returns_integers(self, codec):
        assert np.issubdtype(codec.quantize(np.ones((8, 8)), 50).dtype, np.integer)


class TestDequantize:
    def test_multiplies_by_table(self, codec):
        ones = np.ones((8, 8), dtype=int)
        assert np.array_equal(codec.dequantize(ones, 50), EncoderDecoder.LUMINANCE_TABLE)


class TestEncode:
    def test_flat_grey_128_encodes_to_zeros(self, codec):
        assert np.all(codec.encode(np.full((8, 8), 128), 50) == 0)

    def test_wrong_shape_raises(self, codec):
        with pytest.raises(ValueError):
            codec.encode(np.zeros((4, 4)), 50)

    def test_lower_quality_gives_more_zeros(self, codec):
        block = np.random.default_rng(3).integers(0, 256, (8, 8))
        zeros_q90 = np.sum(codec.encode(block, 90) == 0)
        zeros_q10 = np.sum(codec.encode(block, 10) == 0)
        assert zeros_q10 > zeros_q90


class TestDecode:
    def test_zeros_decode_to_grey_128(self, codec):
        assert np.all(codec.decode(np.zeros((8, 8)), 50) == 128)

    def test_output_is_uint8_in_range(self, codec):
        out = codec.decode(np.full((8, 8), 50), 1)  # huge values -> clipped
        assert out.dtype == np.uint8

    def test_wrong_shape_raises(self, codec):
        with pytest.raises(ValueError):
            codec.decode(np.zeros((8, 7)), 50)

    def test_high_quality_round_trip_is_almost_lossless(self, codec):
        block = np.random.default_rng(4).integers(0, 256, (8, 8))
        out = codec.decode(codec.encode(block, 100), 100)
        assert np.max(np.abs(out.astype(int) - block)) <= 2
