from dataclasses import dataclass

from ...data_types import ImageSize
from ...media import MediaItem


@dataclass(frozen=True)
class ShownFile:
    """
    File of the shown picture as it is on disk now.

    Attributes
    ----------
    item : MediaItem
        Open image or video.
    version : str | None
        Version of the file; ``None`` when it cannot be read.
    size : ImageSize | None
        Upright size of the picture; ``None`` when the image cannot be read.
    error : str | None
        Why the file cannot be read; ``None`` when it can.
    is_brightness_adjusted : bool
        Whether an image of more than 8 bits per pixel is shown and recognized scaled to 8.
    """

    item: MediaItem
    version: str | None
    size: ImageSize | None
    error: str | None = None
    is_brightness_adjusted: bool = False
