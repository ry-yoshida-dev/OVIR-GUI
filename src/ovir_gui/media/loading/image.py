from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from PIL import Image, ImageOps

from .brightness_scaling import BrightnessScaling
from .too_large import PictureTooLargeError


@dataclass(frozen=True, eq=False)
class LoadedImage:
    """
    Image read from disk, upright according to its EXIF orientation.

    Images of up to ``MAXIMUM_PIXEL_COUNT`` pixels are read, e.g. an orthophoto of 22,000 x 22,000 pixels, which takes
    2 GB of memory once decoded. The limit replaces the much lower one of Pillow, which is meant for servers receiving
    files from strangers, and is applied before any pixel is decoded.

    Attributes
    ----------
    path : Path
        Source file.
    image : Image.Image
        RGB pixels given to the model; grayscale of more than 8 bits is scaled to the range of the picture.
    """

    MAXIMUM_PIXEL_COUNT: ClassVar[int] = 500_000_000

    path: Path
    image: Image.Image

    @classmethod
    @contextmanager
    def opened(cls, path: Path) -> Generator[Image.Image]:
        """
        Image file with its header read and its size checked, its pixels not decoded yet.

        Parameters
        ----------
        path : Path
            Image file.

        Yields
        ------
        Image.Image
            Lazily decoded image as stored, closed when the block ends.

        Raises
        ------
        PictureTooLargeError
            If the image has more than ``MAXIMUM_PIXEL_COUNT`` pixels.
        OSError
            If the file cannot be read as an image.
        """
        try:
            source: Image.Image = Image.open(path)
        except Image.DecompressionBombError as error:
            raise PictureTooLargeError(path, cls.MAXIMUM_PIXEL_COUNT) from error
        with source:
            pixel_count: int = source.width * source.height
            if pixel_count > cls.MAXIMUM_PIXEL_COUNT:
                raise PictureTooLargeError(path, cls.MAXIMUM_PIXEL_COUNT, pixel_count)
            yield source

    @classmethod
    def open(cls, path: Path, shown_side: int | None = None) -> "LoadedImage":
        """
        Read an image file.

        Parameters
        ----------
        path : Path
            Image file.
        shown_side : int | None, optional
            Size the image is shown at; a JPEG is then decoded at a fraction of its size that is still at least this
            large, which is much faster. The full size by default.

        Returns
        -------
        LoadedImage
            Upright RGB image.

        Raises
        ------
        PictureTooLargeError
            If the image has more than ``MAXIMUM_PIXEL_COUNT`` pixels.
        OSError
            If the file cannot be read as an image.
        """
        with cls.opened(path) as source:
            if shown_side is not None:
                _ = source.draft("RGB", (shown_side, shown_side))
            # Turned upright in place, the decoded pixels are copied only once, into the RGB image kept after closing.
            _ = ImageOps.exif_transpose(source, in_place=True)
            is_deep: bool = BrightnessScaling.is_needed_for(source)
            rgb_image: Image.Image = (BrightnessScaling.scaled(source) if is_deep else source).convert("RGB")
        return cls(path=path, image=rgb_image)


# Pillow applies its own limit to every file it opens, including those read by other modules.
Image.MAX_IMAGE_PIXELS = LoadedImage.MAXIMUM_PIXEL_COUNT
