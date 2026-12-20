import math
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from threading import Lock
from typing import ClassVar

from .cache import PicturePreviewCache


class FileVersions:
    """
    Versions of the open files, naming their pictures so that the browser keeps them instead of asking again.

    Every state of the page lists every open file, many times a second during playback, so a version is read once and
    remembered; every version is read again once the last reading is older than the refresh interval, so that a file
    changed on disk is shown anew within that time. Safe to use from several threads.
    """

    REFRESH_SECONDS: ClassVar[float] = 5.0

    def __init__(self) -> None:
        self._lock: Lock = Lock()
        self._versions: Mapping[Path, str | None] = {}
        self._read_time: float = -math.inf

    def versions_of(self, paths: Sequence[Path]) -> Mapping[Path, str | None]:
        """
        Versions of files, read from the file system only for new files or when the refresh interval has passed.

        A reading calls the file system once per file, so call it off the event loop.

        Parameters
        ----------
        paths : Sequence[Path]
            Open files.

        Returns
        -------
        Mapping[Path, str | None]
            Version of each file, ``None`` for a file that cannot be inspected; it may hold other files too.
        """
        now: float = time.monotonic()
        with self._lock:
            known: Mapping[Path, str | None] = self._versions
            is_due: bool = now - self._read_time >= self.REFRESH_SECONDS
        unread: list[Path] = list(paths) if is_due else [path for path in paths if path not in known]
        if not unread:
            return known
        read: dict[Path, str | None] = {path: self._version_of(path) for path in unread}
        with self._lock:
            if is_due:
                self._versions = read
                self._read_time = now
            else:
                self._versions = {**self._versions, **read}
            return self._versions

    @staticmethod
    def _version_of(path: Path) -> str | None:
        try:
            return PicturePreviewCache.version_of(path)
        except OSError:
            return None
