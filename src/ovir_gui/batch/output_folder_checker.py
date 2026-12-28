from pathlib import Path
from typing import ClassVar
from uuid import uuid4


class OutputFolderChecker:
    """
    Finds out whether files can be written to a folder before the work producing them starts.

    A folder that does not exist is created for the check and removed again with the parents created for it, so a run
    failing later leaves no empty folder behind.
    """

    PROBE_CONTENT: ClassVar[bytes] = b"ovir-gui"

    def __init__(self, directory: Path) -> None:
        """
        Name the folder to check.

        Parameters
        ----------
        directory : Path
            Folder files are to be written to; it need not exist.
        """
        self._directory: Path = directory

    def require_writable(self) -> None:
        """
        Write a file to the folder and delete it again.

        Raises
        ------
        OSError
            If the folder cannot be created or no file can be written to it.
        """
        created: list[Path] = []
        try:
            for directory in self._missing_directories():
                directory.mkdir(exist_ok=True)
                created.append(directory)
            # A name of its own instead of the tempfile module, which retries refused folders on Windows for very long.
            probe: Path = self._directory / f".ovir-gui-{uuid4().hex}.tmp"
            try:
                _ = probe.write_bytes(self.PROBE_CONTENT)
            finally:
                probe.unlink(missing_ok=True)
        finally:
            self._remove(created)

    def _missing_directories(self) -> list[Path]:
        missing: list[Path] = []
        for directory in (self._directory, *self._directory.parents):
            if directory.exists():
                break
            missing.append(directory)
        return missing[::-1]

    @staticmethod
    def _remove(created: list[Path]) -> None:
        for directory in reversed(created):
            try:
                directory.rmdir()
            except OSError:
                # Another program put something into it meanwhile.
                return
