# battle.py - compare JPEG and JPEG2000 at a similar file size.

import io
import numpy as np
from PIL import Image

from services import ffmpeg, images
from services.metrics import psnr_value, ssim_value


def compress_to_target(image_bytes, codec, target_size):
    # Try different quality values to approach the requested file size.
    extension = "jpg" if codec == "jpeg" else "jp2"
    output_name = f"output.{extension}"

    low, high = 2, 31
    best_data = None
    best_difference = float("inf")

    while low <= high:
        quality = (low + high) // 2

        if codec == "jpeg":
            args = ffmpeg.jpeg_args(
                "input.png", output_name, quality
            )
        else:
            args = ffmpeg.jpeg2000_args(
                "input.png", output_name, quality
            )

        data = ffmpeg.run_job(
            {"input.png": image_bytes},
            args,
            output_name,
        )

        difference = abs(len(data) - target_size)

        if difference < best_difference:
            best_difference = difference
            best_data = data

        # Higher quality values generally mean smaller files.
        if len(data) > target_size:
            low = quality + 1
        else:
            high = quality - 1

    return best_data


def evaluate(image, codec, target_size):
    original = images.to_rgb(image)
    original_array = np.array(original)

    encoded = compress_to_target(
        images.to_png(original), codec, target_size
    )

    # Ask FFmpeg to decode the compressed file back to PNG.
    extension = "jpg" if codec == "jpeg" else "jp2"
    decoded_png = ffmpeg.run_job(
        {f"input.{extension}": encoded},
        ["-i", f"input.{extension}",
         *ffmpeg.SINGLE_IMAGE, "decoded.png"],
        "decoded.png",
    )

    decoded = Image.open(io.BytesIO(decoded_png)).convert("RGB")
    decoded_array = np.array(decoded)

    _, psnr = psnr_value(original_array, decoded_array)
    ssim = ssim_value(original_array, decoded_array)

    return {
        "file_size_bytes": len(encoded),
        "psnr_db": None if np.isinf(psnr) else float(psnr),
        "ssim": ssim,
    }


def battle(image, target_size):
    return {
        "target_size_bytes": target_size,
        "jpeg": evaluate(image, "jpeg", target_size),
        "jpeg2000": evaluate(image, "jpeg2000", target_size),
    }