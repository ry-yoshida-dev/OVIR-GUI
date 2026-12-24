import os
import stat
import tempfile
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .names import PictureNames


class ExportTargets:
    """
    Files one export writes: never the same file twice and never over an open media file.

    Files left by an earlier export are replaced, each in one step, so a failed write leaves it intact; whatever else
    the directory holds is not touched.
    """

    def __init__(self, media_paths: Iterable[Path]) -> None:
        """
        Reserve the open media files.

        Parameters
        ----------
        media_paths : Iterable[Path]
            Open media files, which must be kept.
        """
        self._real_directories: dict[Path, str] = {}
        self._occupied: set[str] = {self._identity_of(path) for path in media_paths}
        self._claimed_paths: list[Path] = []

    @property
    def claimed_paths(self) -> tuple[Path, ...]:
        """
        Files reserved or written so far, written or about to be.

        Returns
        -------
        tuple[Path, ...]
            Files in the order they were claimed or written.
        """
        return tuple(self._claimed_paths)

    def claim(self, target: Path) -> Path:
        """
        Reserve a file to write.

        Parameters
        ----------
        target : Path
            Wanted file.

        Returns
        -------
        Path
            ``target``, or the file numbered next to it when the wanted one is reserved or an open media file.
        """
        candidate: Path = target
        number: int = 1
        while self._identity_of(candidate) in self._occupied:
            number += 1
            candidate = target.with_name(f"{target.stem}_{number}{target.suffix}")
        self._occupied.add(self._identity_of(candidate))
        self._claimed_paths.append(candidate)
        return candidate

    def is_taken(self, path: Path) -> bool:
        """
        Whether a file is reserved by this export or an open media file.

        Parameters
        ----------
        path : Path
            File to look up.

        Returns
        -------
        bool
            Whether the file must stay as it is.
        """
        return self._identity_of(path) in self._occupied

    @contextmanager
    def writing(self, target: Path) -> Generator[Path]:
        """
        Write a file under exactly this name, replacing an earlier one only once the new one is complete.

        The file is noted for ``claimed_paths``, whether it was claimed or, as label files, not. An error naming the
        partial file is made to name the target.

        Parameters
        ----------
        target : Path
            File to write; its directory is created when missing.

        Yields
        ------
        Path
            Hidden file next to the target with its suffix, not created yet, taking its place when the block ends
            without an error and removed otherwise.

        Raises
        ------
        OSError
            If the directory or the file cannot be written.
        """
        self._claimed_paths.append(target)
        # A symbolic link stays while the file it points to is replaced.
        real_target: Path = Path(os.path.realpath(target))
        partial: Path = real_target.with_name(f".{uuid4().hex}.partial{real_target.suffix}")
        try:
            real_target.parent.mkdir(parents=True, exist_ok=True)
            yield partial
            if real_target.is_file():
                partial.chmod(stat.S_IMODE(real_target.stat().st_mode))
            partial.replace(real_target)
        except OSError as error:
            if error.filename is not None and Path(os.fsdecode(error.filename)) == partial:
                error.filename = str(target)
                error.filename2 = None
            raise
        finally:
            partial.unlink(missing_ok=True)

    def write_together(self, directory: Path, write: Callable[[Path], Iterable[Path]]) -> tuple[Path, ...]:
        """
        Write several files through a function writing to a directory, moving them into place once all are complete.

        Parameters
        ----------
        directory : Path
            Existing directory the files belong to.
        write : Callable[[Path], Iterable[Path]]
            Writes the files below the directory it is given and returns them.

        Returns
        -------
        tuple[Path, ...]
            Files in place, in the order returned.

        Raises
        ------
        OSError
            If a file cannot be written.
        """
        written: list[Path] = []
        with tempfile.TemporaryDirectory(prefix=".ovir_export_", dir=directory) as temporary:
            for complete in write(Path(temporary)):
                target: Path = directory / complete.relative_to(temporary)
                with self.writing(target) as partial:
                    complete.replace(partial)
                written.append(target)
        return tuple(written)

    def _identity_of(self, path: Path) -> str:
        directory: Path = path.parent
        if directory not in self._real_directories:
            self._real_directories[directory] = os.path.realpath(directory)
        return PictureNames.folded(os.path.join(self._real_directories[directory], path.name))
