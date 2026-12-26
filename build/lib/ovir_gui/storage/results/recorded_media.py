from dataclasses import dataclass
from pathlib import Path

from ...media import MediaStamp


@dataclass(frozen=True)
class RecordedMedia:
    """
    Media file listed in a results archive, compared with the file as it is now.

    Attributes
    ----------
    path : Path
        Media file.
    stamp : MediaStamp
        Stamp the file had when its pictures were read.
    is_changed : bool
        Whether the file has another stamp now, so its results no longer apply; False for a file that cannot be
        reached, such as one on a disconnected drive.
    """

    path: Path
    stamp: MediaStamp
    is_changed: bool
