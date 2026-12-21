# chroma.py - chroma subsampling (4:4:4, 4:2:2, 4:2:0).
# The image goes to YUV, the U and V planes keep only one value per group of
# pixels (the group's average), and it goes back to RGB. Luma (Y) is never
# touched, so the result shows how much colour detail each mode throws away.

import numpy as np

from services.color import ColorTranslator


class ChromaSubsampler:
    # mode -> (vertical factor, horizontal factor) applied to U and V
    MODES = {
        "4:4:4": (1, 1),  # full chroma resolution, nothing removed
        "4:2:2": (1, 2),  # half the chroma columns
        "4:2:0": (2, 2),  # half the chroma columns and half the rows
    }

    def __init__(self):
        self.translator = ColorTranslator()

    def _subsample_plane(self, plane, fy, fx):
        height, width = plane.shape
        # If the size is not a multiple of the factor, repeat the last
        # row/column so every group is complete (cropped again at the end).
        plane = np.pad(plane, ((0, -height % fy), (0, -width % fx)), mode="edge")
        h, w = plane.shape
        # Average each fy x fx group of pixels...
        small = plane.reshape(h // fy, fy, w // fx, fx).mean(axis=(1, 3))
        # ...and repeat that average back over the group (upsampling)
        full = small.repeat(fy, axis=0).repeat(fx, axis=1)
        return full[:height, :width]

    def apply(self, rgb, mode):
        """RGB array (height, width, 3) -> RGB uint8 array with `mode` subsampling applied."""
        if mode not in self.MODES:
            raise ValueError(f"Mode must be one of {', '.join(self.MODES)}")
        fy, fx = self.MODES[mode]

        rgb = np.asarray(rgb, dtype=float)
        # ColorTranslator works element by element, so it converts whole planes at once
        y, u, v = self.translator.rgb_to_yuv(rgb[..., 0], rgb[..., 1], rgb[..., 2])

        u = self._subsample_plane(u, fy, fx)
        v = self._subsample_plane(v, fy, fx)

        r, g, b = self.translator.yuv_to_rgb(y, u, v)
        result = np.stack([r, g, b], axis=-1)
        return np.clip(np.round(result), 0, 255).astype(np.uint8)
