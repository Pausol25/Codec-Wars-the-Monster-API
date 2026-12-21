# images.py - reading/writing image files in memory and resizing them.
# Used by the API, which receives and returns images as raw bytes.

import io

from PIL import Image, UnidentifiedImageError

# Modes that PNG can store as they are; anything else (CMYK, P, ...) is converted.
_PNG_MODES = ("L", "LA", "RGB", "RGBA")


def open_image(data):
    """Bytes of an image file -> Pillow image. ValueError if it is not a valid image."""
    try:
        image = Image.open(io.BytesIO(data))
        image.load()  # Image.open is lazy: force decoding to catch broken files now
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ValueError("The file is not a valid image") from error
    return image


def to_png(image):
    """Pillow image -> bytes of a PNG file (lossless, so the result shows only our processing)."""
    if image.mode not in _PNG_MODES:
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def to_rgb(image):
    """Any Pillow image -> RGB. Transparent pixels become white (like MiniJPEG.to_grayscale),
    instead of the hidden colour they store, which is often black."""
    image = image.convert("RGBA")
    background = Image.new("RGBA", image.size, (255, 255, 255, 255))
    return Image.alpha_composite(background, image).convert("RGB")


def resize(image, width, height):
    # Bicubic interpolation, the same default FFmpeg's scale filter uses (S1, exercise 4).
    return image.resize((width, height), Image.Resampling.BICUBIC)
