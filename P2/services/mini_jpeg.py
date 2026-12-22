# mini_jpeg.py - whole-image Mini-JPEG: splits a grayscale image into
# 8x8 blocks and runs each one through DCT/quantization -> zigzag -> RLE.

import numpy as np
from PIL import Image

from services.dct import EncoderDecoder
from services.metrics import psnr_value
from services.rle import RLE
from services.zigzag import ZigZag


class MiniJPEG:
    def __init__(self):
        self.codec = EncoderDecoder()
        self.zigzag = ZigZag()
        self.rle = RLE()

    def load_image(self, image_path):
        return self.to_grayscale(Image.open(image_path))

    def to_grayscale(self, image):
        # Pillow image -> 2D uint8 array. Transparent pixels become white.
        image = image.convert("RGBA")

        background = Image.new("RGBA", image.size, (255, 255, 255, 255))
        image = Image.alpha_composite(background, image)

        image = image.convert("L")

        return np.array(image)

    def _padded_size(self, size):
        # round up to the next multiple of 8
        return ((size + 7) // 8) * 8

    def encode_image(self, image, quality):
        height, width = image.shape

        # If the size is not a multiple of 8, repeat the last row/column
        # so the border pixels are also encoded (like real JPEG does).
        pad_h = self._padded_size(height) - height
        pad_w = self._padded_size(width) - width
        image = np.pad(image, ((0, pad_h), (0, pad_w)), mode="edge")

        encoded_blocks = []
        for i in range(0, image.shape[0], 8):
            for j in range(0, image.shape[1], 8):
                block = image[i:i+8, j:j+8]

                coefficients = self.codec.encode(block, quality)
                values = self.zigzag.zigzag(coefficients)
                encoded = self.rle.rle(values)

                encoded_blocks.append(encoded)

        return encoded_blocks

    def decode_image(self, encoded_blocks, image_shape, quality):
        height, width = image_shape
        padded_h = self._padded_size(height)
        padded_w = self._padded_size(width)
        image = np.zeros((padded_h, padded_w), dtype=np.uint8)

        block_index = 0

        for i in range(0, padded_h, 8):
            for j in range(0, padded_w, 8):
                values = self.rle.inverse_rle(encoded_blocks[block_index])
                coefficients = self.zigzag.inverse_zigzag(values)
                block = self.codec.decode(coefficients, quality)

                image[i:i+8, j:j+8] = block
                block_index += 1

        # remove the padding added by encode_image
        return image[:height, :width]

    def evaluate(self, image, quality):
        # Encode + decode the image and measure the result, like S1 exercise 8:
        # size = number of (value, count) RLE pairs, quality = PSNR vs the original.
        encoded = self.encode_image(image, quality)
        decoded = self.decode_image(encoded, image.shape, quality)

        rle_pairs = 0
        for block in encoded:
            rle_pairs += len(block)

        mse, psnr = psnr_value(image, decoded)

        height, width = image.shape
        return {
            "width": width,
            "height": height,
            "quality": quality,
            "blocks": len(encoded),
            "original_values": width * height,
            "rle_pairs": rle_pairs,
            "mse": float(mse),
            "psnr_db": float(psnr),
        }
