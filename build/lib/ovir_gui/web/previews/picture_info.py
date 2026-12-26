from dataclasses import dataclass


@dataclass(frozen=True)
class PictureInfo:
    """
    Version, upright size and depth of an image file.

    Attributes
    ----------
    version : str
        Modification time and size of the file, changing whenever the file changes.
    width : int
        Upright width in pixels.
    height : int
        Upright height in pixels.
    is_brightness_adjusted : bool
        Whether the picture has more than 8 bits per pixel and is shown and recognized scaled to 8.
    """

    version: str
    width: int
    height: int
    is_brightness_adjusted: bool
