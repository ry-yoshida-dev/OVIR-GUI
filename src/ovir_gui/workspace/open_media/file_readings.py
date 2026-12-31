from dataclasses import dataclass
from pathlib import Path

from ...media import MediaItem, MediaStamp


@dataclass(frozen=True)
class FileReadings:
    """
    What the open files are like on disk, read off the owning thread.

    Attributes
    ----------
    stamps : dict[Path, MediaStamp]
        Stamp of every file that could be reached.
    reopened : tuple[MediaItem, ...]
        Videos that changed since the previous reading, with the frame count, frame rate and size they have now.
    """

    stamps: dict[Path, MediaStamp]
    reopened: tuple[MediaItem, ...]

    @classmethod
    def from_media_items(cls, items: tuple[MediaItem, ...], known: dict[Path, MediaStamp]) -> "FileReadings":
        """
        Read the stamps of files, and the changed videos again.

        Parameters
        ----------
        items : tuple[MediaItem, ...]
            Open files.
        known : dict[Path, MediaStamp]
            Stamps of the previous reading.

        Returns
        -------
        FileReadings
            Stamps and changed videos. A file that cannot be reached has no stamp, and neither has a changed video
            that cannot be read, e.g. while it is still being written, so the next reading tries it again.
        """
        stamps: dict[Path, MediaStamp] = {}
        reopened: list[MediaItem] = []
        for item in items:
            previous: MediaStamp | None = known.get(item.path)
            try:
                stamp: MediaStamp = MediaStamp.from_path(item.path)
                if item.is_video and previous is not None and stamp != previous:
                    reopened.append(MediaItem.open(item.path))
            except (OSError, ValueError):
                continue
            stamps[item.path] = stamp
        return cls(stamps, tuple(reopened))
