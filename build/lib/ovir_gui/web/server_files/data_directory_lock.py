import errno
import logging
import os
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import ClassVar

from ..launch_error import LaunchError

LOGGER: logging.Logger = logging.getLogger(__name__)


class DataDirectoryLock:
    """
    Keeps a second server off a data directory.

    Every server writes all of its results, so the one stopped last would drop those of the other.

    The operating system holds the lock on the file ``.lock`` for the process and releases it however the process
    ends, so a crash never leaves the directory locked. The file itself stays. Windows releases the lock of an ended
    process a moment later, so there the lock is tried again for ``WINDOWS_RELEASE_SECONDS``.
    """

    FILE_NAME: ClassVar[str] = ".lock"
    HELD_ERRORS: ClassVar[frozenset[int]] = frozenset({errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, errno.EDEADLK})
    WINDOWS_RELEASE_SECONDS: ClassVar[float] = 3.0
    WINDOWS_RETRY_SECONDS: ClassVar[float] = 0.1

    def __init__(self, directory: Path) -> None:
        """
        Name the directory to lock; ``held`` locks it.

        Parameters
        ----------
        directory : Path
            Data directory; created when missing.
        """
        self._directory: Path = directory

    @contextmanager
    def held(self) -> Generator[None]:
        """
        Hold the directory while the block runs.

        On a file system without locks, as some network drives, the block runs without one after a warning.

        Yields
        ------
        None
            Once the lock is held.

        Raises
        ------
        LaunchError
            If another server holds the directory or it cannot be written.
        """
        try:
            self._directory.mkdir(parents=True, exist_ok=True)
            descriptor: int = os.open(self._directory / self.FILE_NAME, os.O_RDWR | os.O_CREAT, 0o600)
        except OSError as error:
            raise LaunchError(f"The data directory {self._directory} cannot be written: {error.strerror}.") from error
        try:
            self._acquire(descriptor)
            yield
        finally:
            os.close(descriptor)

    def _acquire(self, descriptor: int) -> None:
        try:
            if sys.platform == "win32":
                self._acquire_on_windows(descriptor)
            else:
                import fcntl

                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in self.HELD_ERRORS:
                raise LaunchError(
                    f"OVIR is already running with the data directory {self._directory}. Use its page, stop it "
                    + "first, or start with another directory (--data-dir)."
                ) from error
            LOGGER.warning("%s cannot be locked (%s); do not start a second server on it.", self._directory, error)

    def _acquire_on_windows(self, descriptor: int) -> None:
        if sys.platform == "win32":
            import msvcrt

            deadline: float = time.monotonic() + self.WINDOWS_RELEASE_SECONDS
            while True:
                try:
                    msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
                    return
                except OSError as error:
                    if error.errno not in self.HELD_ERRORS or time.monotonic() >= deadline:
                        raise
                time.sleep(self.WINDOWS_RETRY_SECONDS)
