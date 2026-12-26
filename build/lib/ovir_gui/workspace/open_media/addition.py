from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from pathlib import Path

from ...media import MediaCollection, MediaItem


@dataclass(frozen=True, eq=False)
class OpenedMedia:
    """
    Image and video files read from user-given paths off the owning thread, ready to be added to the open media.

    Attributes
    ----------
    collection : MediaCollection
        New files found in the existing paths and counts of the paths that added nothing.
    items : tuple[MediaItem, ...]
        Files of ``collection`` that could be read, in its order.
    unreadable : tuple[str, ...]
        Name and error of every given path that may not be looked at, and of every file of ``collection`` that could
        not be read.
    missing_count : int
        Given paths that do not exist.
    unreachable_paths : tuple[Path, ...], optional
        Given paths that may exist but cannot be looked at now: their folder is missing too, as on a disconnected
        drive, or looking at them failed.
    """

    collection: MediaCollection
    items: tuple[MediaItem, ...]
    unreadable: tuple[str, ...]
    missing_count: int
    unreachable_paths: tuple[Path, ...] = ()

    @classmethod
    def read(
        cls,
        paths: Sequence[Path],
        known_paths: Collection[Path],
        is_permitted: Callable[[Path], bool] = lambda path: True,
    ) -> "OpenedMedia":
        """
        Find and read the files of the given paths; touches only the file system, so it is safe on any thread.

        Parameters
        ----------
        paths : Sequence[Path]
            Files and directories chosen by the user.
        known_paths : Collection[Path]
            Resolved files that are already open.
        is_permitted : Callable[[Path], bool], optional
            Whether a file may be opened, given its resolved path; every file by default.

        Returns
        -------
        OpenedMedia
            Files read and the paths that added nothing.
        """
        existing_paths: list[Path] = []
        unreadable: list[str] = []
        missing_count: int = 0
        unreachable_paths: list[Path] = []
        for path in paths:
            try:
                _ = path.stat()
            except (FileNotFoundError, NotADirectoryError):
                missing_count += 1
                if not path.parent.is_dir():
                    unreachable_paths.append(path)
            except OSError as error:
                unreadable.append(f"{path.name} ({error})")
                unreachable_paths.append(path)
            except ValueError as error:
                unreadable.append(f"{path.name} ({error})")
            else:
                existing_paths.append(path)
        collection: MediaCollection = MediaCollection.gather(existing_paths, known_paths, is_permitted)
        items: list[MediaItem] = []
        for path in collection.media_paths:
            try:
                _ = path.stat()
                items.append(MediaItem.open(path))
            except (OSError, ValueError) as error:
                unreadable.append(f"{path.name} ({error})")
        return cls(
            collection=collection,
            items=tuple(items),
            unreadable=tuple(unreadable),
            missing_count=missing_count,
            unreachable_paths=tuple(unreachable_paths),
        )
