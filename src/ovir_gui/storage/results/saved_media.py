from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SavedMedia:
    """
    Media file the results folder holds results of.

    Attributes
    ----------
    path : Path
        Image or video file, whether or not it still exists.
    byte_count : int
        Room its results of every profile take, in bytes.
    """

    path: Path
    byte_count: int
