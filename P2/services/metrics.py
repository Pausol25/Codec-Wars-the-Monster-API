# metrics.py - image quality metrics shared by Mini-JPEG, FFmpeg and the battle.

import numpy as np
from skimage.metrics import structural_similarity


def psnr_value(original, compressed):
    # cast to float first: in uint8, 0 - 255 would wrap around
    mse = np.mean((original.astype(float) - compressed.astype(float)) ** 2)
    if mse == 0:
        return mse, float("inf")
    return mse, 10 * np.log10(255 ** 2 / mse)


def ssim_value(original, compressed):
    # Compare the structure of the original and compressed images.
    size = min(7, original.shape[0], original.shape[1])
    if size % 2 == 0:
        size -= 1
    if size < 3:
        raise ValueError("Image must be at least 3x3 pixels for SSIM")

    return float(structural_similarity(
        original, compressed,
        data_range=255,
        channel_axis=2,
        win_size=size,
    ))
