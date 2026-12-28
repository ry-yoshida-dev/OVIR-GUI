import hashlib
import re
import shutil
from collections.abc import Iterable
from pathlib import Path
from typing import BinaryIO, ClassVar

from file_handler import AtomicFile

from ..files.abandoned_partial_remover import AbandonedPartialRemover


class UploadStore:
    """
    Default folder receiving the images and videos sent from a browser, which cannot tell the server where they are.

    Uploaded files are kept under ``uploads`` in the data directory with the relative folder path they were dropped
    with, so that they can be opened, detected and remembered like any other media file. Sending the same file again
    reuses the stored copy, which keeps its results; a different file of the same name is stored under a numbered
    name instead of replacing the first one. Uploads are kept until they are deleted, e.g. once no task opens them.
    """

    DIRECTORY_NAME: ClassVar[str] = "uploads"
    FALLBACK_FILE_NAME: ClassVar[str] = "upload"
    SKIPPED_PARTS: ClassVar[frozenset[str]] = frozenset({"", ".", ".."})
    CHUNK_BYTE_COUNT: ClassVar[int] = 8 * 1024 * 1024
    PARTIAL_SUFFIX: ClassVar[str] = ".partial"
    PARTIAL_PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"\.[0-9a-f]{32}\.partial")

    def __init__(self, root_directory: Path) -> None:
        """
        Keep the uploads of a data directory.

        Parameters
        ----------
        root_directory : Path
            Data directory holding the ``uploads`` folder.
        """
        self._directory: Path = root_directory / self.DIRECTORY_NAME

    @property
    def directory(self) -> Path:
        """
        Folder holding the uploaded files.

        Returns
        -------
        Path
            ``uploads`` under the data directory; created on the first upload.
        """
        return self._directory

    def save(self, relative_name: str, content: BinaryIO) -> Path:
        """
        Store one uploaded file, streaming it to disk so that large videos are never held in memory.

        Parameters
        ----------
        relative_name : str
            File name sent by the browser, possibly with the folders it was dropped in, separated by slashes or
            backslashes.
            Parts leading outside the folder are dropped.
        content : BinaryIO
            File content, read from its current position to its end.

        Returns
        -------
        Path
            Stored file: an existing copy with the same content, or a new file.

        Raises
        ------
        OSError
            If the file cannot be written.
        """
        target: Path = self._directory.joinpath(*self._safe_parts(relative_name))
        with AtomicFile(target).staged() as partial:
            digest: str = self._copy_with_digest(content, partial)
            size: int = partial.stat().st_size
            candidate: Path = target
            copy_number: int = 0
            while candidate.exists():
                if candidate.is_file() and candidate.stat().st_size == size and self._digest_of(candidate) == digest:
                    return candidate
                copy_number += 1
                candidate = target.with_name(f"{target.stem}-{copy_number}{target.suffix}")
            partial.replace(candidate)
            return candidate

    def stored_files(self) -> tuple[Path, ...]:
        """
        Every uploaded file, without the partial files of uploads being written.

        Returns
        -------
        tuple[Path, ...]
            Resolved paths, named as open media are; empty before the first upload.
        """
        if not self._directory.is_dir():
            return ()
        return tuple(
            path.resolve()
            for path in sorted(self._directory.rglob("*"))
            if path.is_file() and not (path.name.startswith(".") and path.name.endswith(self.PARTIAL_SUFFIX))
        )

    def remove_abandoned_partials(self) -> int:
        """
        Delete the partial files uploads cut off by a crash or a power loss left behind.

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

    def delete(self, paths: Iterable[Path]) -> None:
        """
        Delete uploaded files, and the folders they leave empty.

        Parameters
        ----------
        paths : Iterable[Path]
            Uploaded files, as ``stored_files`` names them; files outside the folder and missing ones are skipped.

        Raises
        ------
        OSError
            If a file cannot be deleted.
        """
        directory: Path = self._directory.resolve()
        for path in paths:
            if not path.is_relative_to(directory):
                continue
            path.unlink(missing_ok=True)
            folder: Path = path.parent
            while folder != directory and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent

    def _safe_parts(self, relative_name: str) -> tuple[str, ...]:
        parts: tuple[str, ...] = tuple(
            part.strip().replace(":", "_")
            for part in relative_name.replace("\\", "/").split("/")
            if part.strip() not in self.SKIPPED_PARTS
        )
        return parts or (self.FALLBACK_FILE_NAME,)

    @classmethod
    def _copy_with_digest(cls, content: BinaryIO, destination: Path) -> str:
        with destination.open("wb") as output:
            shutil.copyfileobj(content, output, cls.CHUNK_BYTE_COUNT)
        return cls._digest_of(destination)

    @staticmethod
    def _digest_of(path: Path) -> str:
        with path.open("rb") as source:
            return hashlib.file_digest(source, "sha256").hexdigest()
