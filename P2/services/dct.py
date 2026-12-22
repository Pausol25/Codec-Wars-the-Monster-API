# dct.py - DCT + quantization of one 8x8 block (the lossy step of JPEG).

import numpy as np
from scipy.fft import dctn, idctn


class EncoderDecoder:

    # Standard JPEG luminance quantization table
    LUMINANCE_TABLE = np.array([
        [16, 11, 10, 16, 24, 40, 51, 61],
        [12, 12, 14, 19, 26, 58, 60, 55],
        [14, 13, 16, 24, 40, 57, 69, 56],
        [14, 17, 22, 29, 51, 87, 80, 62],
        [18, 22, 37, 56, 68, 109, 103, 77],
        [24, 35, 55, 64, 81, 104, 113, 92],
        [49, 64, 78, 87, 103, 121, 120, 101],
        [72, 92, 95, 98, 112, 100, 103, 99]
    ])

    def dct(self, matrix):
        return dctn(matrix, type=2, norm='ortho')

    def idct(self, matrix):
        return idctn(matrix, type=2, norm='ortho')

    def quantization_table(self, quality):

        if quality < 1 or quality > 100:
            raise ValueError("Quality must be between 1 and 100")

        if quality < 50:
            scale = 5000 / quality
        else:
            scale = 200 - 2 * quality

        table = self.LUMINANCE_TABLE * scale
        table = np.floor((table + 50) / 100)

        # keep every step between 1 and 255
        table = np.clip(table, 1, 255)

        return table.astype(int)

    def quantize(self, coefficients, quality):

        Q = self.quantization_table(quality)

        result = coefficients / Q
        result = np.round(result)

        return result.astype(int)

    def dequantize(self, coefficients, quality):

        Q = self.quantization_table(quality)

        result = coefficients * Q

        return result

    def encode(self, block, quality):

        block = np.asarray(block, dtype=float)

        if block.shape != (8, 8):
            raise ValueError("Block must be 8x8")

        # Level shift
        block = block - 128

        # DCT
        coefficients = self.dct(block)

        # Quantization
        result = self.quantize(coefficients, quality)

        return result

    def decode(self, coefficients, quality):

        coefficients = np.asarray(coefficients)

        if coefficients.shape != (8, 8):
            raise ValueError("Coefficients must be 8x8")

        # Dequantization
        coefficients = self.dequantize(coefficients, quality)

        # Inverse DCT
        block = self.idct(coefficients)

        # Reverse level shift
        block = block + 128

        return np.clip(np.round(block), 0, 255).astype(np.uint8)
