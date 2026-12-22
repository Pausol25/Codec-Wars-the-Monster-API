# dwt.py - one-level 2D Haar wavelet transform (the JPEG2000 idea).
# We got stuck in this task in S1 and asked AI for help to
# implement the dwt and idwt functions (we use pywt with the haar wavelet).
# The S1 show_subbands() plot was left out: it opened a matplotlib window,
# which does not work in an API. subbands() returns the data instead.

import numpy as np
import pywt


class DWT:
    def subbands(self, image):
        # Split the image into its four subbands, in this order:
        # LL (approximation), LH, HL, HH (details). Each is half the size.
        LL, (LH, HL, HH) = pywt.dwt2(image, 'haar')
        return [LL, LH, HL, HH]

    def encode(self, image, step):
        # quantize: divide by the step and round
        return [np.round(band / step) for band in self.subbands(image)]

    def decode(self, bands, step, shape=None):
        # dequantize: multiply back by the step
        LL, LH, HL, HH = [band * step for band in bands]
        image = pywt.idwt2((LL, (LH, HL, HH)), 'haar')
        # With an odd width/height, idwt2 returns one extra row/column:
        # crop back to the original size when we know it.
        if shape is not None:
            image = image[:shape[0], :shape[1]]
        return np.clip(np.round(image), 0, 255).astype(np.uint8)
