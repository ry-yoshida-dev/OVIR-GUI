import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MediaStamp:
    """
    Modification time and size of a media file when it was read, telling whether what was made from it still applies.

    Attributes
    ----------
    mtime_ns : int
        Modification time in nanoseconds.
    size : int
        Size in bytes.
    """

    mtime_ns: int
    size: int

    @classmethod
    def from_path(cls, path: Path) -> "MediaStamp":
        """
        Stamp of a file as it is now.

        Parameters
        ----------
        path : Path
            Media file.

        Returns
        -------
        MediaStamp
            Current modification time and size.

        Raises
        ------
        OSError
            If the file cannot be reached.
        """
        status: os.stat_result = path.stat()
        return cls(mtime_ns=status.st_mtime_ns, size=status.st_size)
