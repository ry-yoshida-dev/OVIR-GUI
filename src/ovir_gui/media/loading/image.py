import logging
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from PIL import ExifTags, Image

from ...data_types import ImageSize
from .brightness_scaling import BrightnessScaling
from .too_large import PictureTooLargeError

LOGGER: logging.Logger = logging.getLogger(__name__)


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
        RGB pixels given to the model; grayscale of more than 8 bits is scaled to the range of the picture, and
        transparent parts are white.
    """

    MAXIMUM_PIXEL_COUNT: ClassVar[int] = 500_000_000
    TRANSPOSING_ORIENTATIONS: ClassVar[frozenset[int]] = frozenset({5, 6, 7, 8})
    UPRIGHT_TURNS: ClassVar[Mapping[int, Image.Transpose]] = {
        2: Image.Transpose.FLIP_LEFT_RIGHT,
        3: Image.Transpose.ROTATE_180,
        4: Image.Transpose.FLIP_TOP_BOTTOM,
        5: Image.Transpose.TRANSPOSE,
        6: Image.Transpose.ROTATE_270,
        7: Image.Transpose.TRANSVERSE,
        8: Image.Transpose.ROTATE_90,
    }
    SELF_TURNING_FORMAT: ClassVar[str] = "TIFF"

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
        # Given a path, Pillow maps the pixels of uncompressed files into memory, which scrambles turned TIFF files.
        with path.open("rb") as file:
            try:
                source: Image.Image = Image.open(file)
            except Image.DecompressionBombError as error:
                raise PictureTooLargeError(path, cls.MAXIMUM_PIXEL_COUNT) from error
            with source:
                pixel_count: int = source.width * source.height
                if pixel_count > cls.MAXIMUM_PIXEL_COUNT:
                    raise PictureTooLargeError(path, cls.MAXIMUM_PIXEL_COUNT, pixel_count)
                try:
                    yield source
                except SyntaxError as error:
                    # Pillow's word for a damaged file, which none of the callers expects of an image.
                    raise OSError(f"{path.name} is damaged: {error}") from error

    @classmethod
    def upright_size_of(cls, source: Image.Image) -> ImageSize:
        """
        Size an image has once it is turned upright.

        Parameters
        ----------
        source : Image.Image
            Image from ``opened``, its pixels not decoded yet.

        Returns
        -------
        ImageSize
            Size of the image ``open`` returns.
        """
        # Pillow turns TIFF files itself while decoding, and tells their upright size from the start.
        is_transposed: bool = (
            source.format != cls.SELF_TURNING_FORMAT and cls._orientation_of(source) in cls.TRANSPOSING_ORIENTATIONS
        )
        if is_transposed:
            return ImageSize(width=source.height, height=source.width)
        return ImageSize(width=source.width, height=source.height)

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
            _ = source.load()
            # Pillow could turn it as well, but fails where any other entry of the EXIF block is damaged.
            orientation: int | None = cls._orientation_of(source)
            turn: Image.Transpose | None = None if orientation is None else cls.UPRIGHT_TURNS.get(orientation)
            rgb_image: Image.Image = cls._rgb_of(source)
            if turn is not None:
                # Frees the decoded pixels, so that a large image is not held three times.
                source.close()
                rgb_image = rgb_image.transpose(turn)
        return cls(path=path, image=rgb_image)

    @staticmethod
    def _rgb_of(source: Image.Image) -> Image.Image:
        if BrightnessScaling.is_needed_for(source):
            return BrightnessScaling.scaled(source).convert("RGB")
        if not source.has_transparency_data:
            return source.convert("RGB")
        # Converted straight to RGB, transparent pixels would show the color stored under them, which is mostly black.
        layered: Image.Image = source.convert("RGBA")
        backed: Image.Image = Image.new("RGB", layered.size, "white")
        backed.paste(layered, mask=layered)
        return backed

    @staticmethod
    def _orientation_of(source: Image.Image) -> int | None:
        """EXIF orientation; ``None`` without any or when the EXIF block is damaged, so the image is not turned."""
        try:
            orientation: object = source.getexif().get(ExifTags.Base.Orientation)
        except Exception as error:  # noqa: BLE001 - a damaged block makes Pillow raise errors of many types.
            LOGGER.warning("Showing an image as stored, as its EXIF block is damaged: %s", error)
            return None
        return orientation if isinstance(orientation, int) else None


# Pillow applies its own limit to every file it opens, including those read by other modules.
Image.MAX_IMAGE_PIXELS = LoadedImage.MAXIMUM_PIXEL_COUNT
