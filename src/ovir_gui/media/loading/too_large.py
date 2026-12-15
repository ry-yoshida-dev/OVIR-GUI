from pathlib import Path
from typing import ClassVar


class PictureTooLargeError(ValueError):
    """Image file with more pixels than are read into memory."""

    PIXELS_PER_MEGAPIXEL: ClassVar[int] = 1_000_000

    def __init__(self, path: Path, maximum_pixel_count: int, pixel_count: int | None = None) -> None:
        """
        Word the message from the sizes.

        Parameters
        ----------
        path : Path
            Image file.
        maximum_pixel_count : int
            Most pixels an image may have.
        pixel_count : int | None, optional
            Pixels of the image; ``None`` when Pillow refused the file before telling its size.
        """
        maximum: int = maximum_pixel_count // self.PIXELS_PER_MEGAPIXEL
        size: str = "" if pixel_count is None else f" ({pixel_count / self.PIXELS_PER_MEGAPIXEL:.0f} megapixels)"
        super().__init__(f"{path.name} is too large{size}; images of up to {maximum} megapixels can be read.")
