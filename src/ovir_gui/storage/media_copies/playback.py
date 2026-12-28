import hashlib
import os
import re
import time
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from file_handler import FileNameSanitizer

from ..files.abandoned_partial_remover import AbandonedPartialRemover


class PlaybackStore:
    """
    Folder caching the browser-playable copies of videos, ``playback`` in the data directory.

    A copy is named after the source path, size and modification time, so editing or replacing the source makes a new
    copy instead of serving a stale one. Copies can be made again from their sources at any time, so the least
    recently played ones are deleted once the copies take more room than a limit.
    """

    DIRECTORY_NAME: ClassVar[str] = "playback"
    SUFFIX: ClassVar[str] = ".mp4"
    PARTIAL_PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"\..+\.partial\.mp4")

    def __init__(self, root_directory: Path) -> None:
        """
        Keep the playable copies of a data directory.

        Parameters
        ----------
        root_directory : Path
            Data directory holding the ``playback`` folder.
        """
        self._directory: Path = root_directory / self.DIRECTORY_NAME

    def path_of(self, source: Path) -> Path:
        """
        Where the copy of a video is kept.

        Parameters
        ----------
        source : Path
            Video file.

        Returns
        -------
        Path
            Copy under the ``playback`` folder.

        Raises
        ------
        OSError
            If the source cannot be read.
        """
        status: os.stat_result = source.stat()
        identity: str = f"{source.resolve()}|{status.st_size}|{status.st_mtime_ns}"
        digest: str = hashlib.sha256(identity.encode()).hexdigest()[:24]
        return self._directory / f"{FileNameSanitizer.shortened(source.stem)}-{digest}{self.SUFFIX}"

    def existing(self, source: Path) -> Path | None:
        """
        Copy of a video, if one was made.

        Parameters
        ----------
        source : Path
            Video file.

        Returns
        -------
        Path | None
            ``None`` when no copy exists or the source cannot be read.
        """
        try:
            copy: Path = self.path_of(source)
        except OSError:
            return None
        return copy if copy.is_file() else None

    def mark_played(self, copy: Path) -> None:
        """
        Note that a copy was just played, so that it is the last one deleted to make room.

        The time of the last access holds it: the modification time stays, as browsers seek in a video by asking for
        parts of the version they know, which that time identifies.

        Parameters
        ----------
        copy : Path
            Copy under the ``playback`` folder; a missing one is skipped.
        """
        try:
            os.utime(copy, ns=(time.time_ns(), copy.stat().st_mtime_ns))
        except FileNotFoundError:
            return

    def discard(self, source: Path) -> None:
        """
        Delete the copy of a video, e.g. before the video itself is deleted.

        Parameters
        ----------
        source : Path
            Video file; nothing happens when it has no copy or cannot be read.

        Raises
        ------
        OSError
            If the copy cannot be deleted.
        """
        copy: Path | None = self.existing(source)
        if copy is not None:
            copy.unlink(missing_ok=True)

    def remove_abandoned_partials(self) -> int:
        """
        Delete the partial copies an encoding cut off by a crash or a power loss left behind.

        Returns
        -------
        int
            Number of files deleted.

        Raises
        ------
        OSError
            If a file cannot be read or deleted.
        """
        return AbandonedPartialRemover.remove(self._directory, self.PARTIAL_PATTERN)

    def keep_within(self, byte_limit: int, kept_sources: Iterable[Path]) -> int:
        """
        Delete the least recently played copies until the copies take no more room than a limit.

        Partial copies being written are never deleted, nor are the copies of the kept videos, even when they alone
        exceed the limit.

        Parameters
        ----------
        byte_limit : int
            Room the copies may take, in bytes.
        kept_sources : Iterable[Path]
            Videos whose copies stay, e.g. the open ones; other files and unreadable ones are skipped.

        Returns
        -------
        int
            Number of copies deleted.

        Raises
        ------
        OSError
            If a copy cannot be read or deleted.
        """
        if not self._directory.is_dir():
            return 0
        kept_copies: set[Path] = set()
        for source in kept_sources:
            try:
                kept_copies.add(self.path_of(source))
            except OSError:
                continue
        copies: list[tuple[float, int, Path]] = []
        for copy in self._directory.glob(f"*{self.SUFFIX}"):
            if copy.name.startswith(".") or not copy.is_file():
                continue
            status: os.stat_result = copy.stat()
            copies.append((status.st_atime, status.st_size, copy))
        total: int = sum(size for _, size, _ in copies)
        deleted_count: int = 0
        for _, size, copy in sorted(copies):
            if total <= byte_limit:
                break
            if copy in kept_copies:
                continue
            copy.unlink(missing_ok=True)
            total -= size
            deleted_count += 1
        return deleted_count
