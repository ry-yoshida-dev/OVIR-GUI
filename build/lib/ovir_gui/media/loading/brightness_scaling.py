from typing import ClassVar

import numpy as np
from PIL import Image


class BrightnessScaling:
    """
    Fits grayscale pictures of more than 8 bits per pixel, e.g. satellite, medical or thermal ones, into 8 bits.

    Pillow cuts such values off at 255 when it converts them, which turns most of these pictures white. Here the
    darkest pixel of the picture becomes black and the brightest one white. Values that are no numbers, which mark
    missing data in floating-point pictures, become black.
    """

    DEEP_MODES: ClassVar[frozenset[str]] = frozenset({"I", "F", "I;16", "I;16L", "I;16B", "I;16N"})
    BLOCK_PIXEL_COUNT: ClassVar[int] = 1 << 20

    @classmethod
    def is_needed_for(cls, image: Image.Image) -> bool:
        """
        Whether a picture holds more than 8 bits per pixel; its pixels are not decoded.

        Parameters
        ----------
        image : Image.Image
            Opened picture.

        Returns
        -------
        bool
            True for 16-bit, 32-bit and floating-point grayscale pictures.
        """
        return image.mode in cls.DEEP_MODES

    @classmethod
    def scaled(cls, image: Image.Image) -> Image.Image:
        """
        Scale a picture to 8 bits.

        Parameters
        ----------
        image : Image.Image
            Picture for which ``is_needed_for`` is true.

        Returns
        -------
        Image.Image
            8-bit grayscale picture of the same size, black where every pixel has the same value.
        """
        values: np.ndarray = np.asarray(image)
        # Worked on in blocks of rows, as the largest pictures would take several gigabytes in floating point.
        row_count: int = max(1, cls.BLOCK_PIXEL_COUNT // max(1, values.shape[1]))
        blocks: list[np.ndarray] = [values[start : start + row_count] for start in range(0, values.shape[0], row_count)]
        ranges: list[tuple[float, float]] = [
            (float(known.min()), float(known.max())) for block in blocks if (known := block[np.isfinite(block)]).size
        ]
        scaled: np.ndarray = np.zeros(values.shape, dtype=np.uint8)
        darkest: float = min((low for low, _ in ranges), default=0.0)
        brightest: float = max((high for _, high in ranges), default=0.0)
        if brightest > darkest:
            for index, block in enumerate(blocks):
                shares: np.ndarray = (block.astype(np.float64) - darkest) / (brightest - darkest)
                shares = np.nan_to_num(shares, nan=0.0, posinf=0.0, neginf=0.0)
                scaled[index * row_count : (index + 1) * row_count] = np.rint(shares * 255.0).astype(np.uint8)
        return Image.fromarray(scaled)
