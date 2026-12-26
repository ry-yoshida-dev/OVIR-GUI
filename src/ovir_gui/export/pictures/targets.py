import os
import shutil
import stat
import tempfile
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager, suppress
from errno import ENOENT
from pathlib import Path
from uuid import uuid4

from .names import PictureNames
from .staged_output import StagedOutput


class ExportTargets:
    """
    Files one export writes: never the same file twice and never over an open media file.

    Files left by an earlier export are replaced, each in one step, so a failed write leaves it intact; whatever else
    the directory holds is not touched. The files and folders it creates are noted, so a stopped export removes them
    without looking at anything else in the directory.

    For a preview the files of the output directory can be written to a staging directory instead, while the export
    goes on naming them as if they were in the output directory.
    """

    def __init__(self, media_paths: Iterable[Path], staging: StagedOutput | None = None) -> None:
        """
        Reserve the open media files.

        Parameters
        ----------
        media_paths : Iterable[Path]
            Open media files, which must be kept.
        staging : StagedOutput | None, optional
            Where the files of the output directory are written instead; ``None`` writes them in place.
        """
        self._staging: StagedOutput | None = staging
        self._real_directories: dict[Path, str] = {}
        self._occupied: set[str] = {self._identity_of(path) for path in media_paths}
        self._created_paths: dict[Path, None] = {}
        self._created_directories: list[Path] = []
        self._replaced_paths: set[Path] = set()

    @property
    def staging_directory(self) -> Path | None:
        """
        Directory the files are written to in place of the output directory.

        Returns
        -------
        Path | None
            ``None`` when they are written in place.
        """
        return None if self._staging is None else self._staging.staging_directory

    def make_directory(self, directory: Path) -> None:
        """
        Create a folder and its missing parents, noting them for ``remove_created``.

        Parameters
        ----------
        directory : Path
            Folder to write to; one that exists is left as it is.

        Raises
        ------
        FileNotFoundError
            If not even the drive or network share of the folder exists.
        OSError
            If a folder cannot be created.
        """
        missing: list[Path] = []
        folder: Path = self._written_place_of(directory)
        while not folder.exists():
            if folder.parent == folder:
                raise FileNotFoundError(ENOENT, os.strerror(ENOENT), str(folder))
            missing.append(folder)
            folder = folder.parent
        for created in reversed(missing):
            created.mkdir(exist_ok=True)
            self._created_directories.append(created)
        if not folder.is_dir():
            raise NotADirectoryError(f"{folder} is a file, not a folder.")

    def remove_created(self) -> tuple[int, int]:
        """
        Remove the files this export created, and the folders it created that are empty then.

        Files it replaced keep their new contents, and files of others are not touched.

        Returns
        -------
        tuple[int, int]
            Files removed, and files that were there before and have been replaced.

        Raises
        ------
        OSError
            If a file cannot be removed, once the others are.
        """
        removed_count: int = 0
        failure: OSError | None = None
        for path in self._created_paths:
            try:
                path.unlink()
                removed_count += 1
            except FileNotFoundError:
                continue
            except OSError as error:
                failure = failure or error
        self._created_paths.clear()
        for directory in reversed(self._created_directories):
            with suppress(OSError):
                directory.rmdir()
        self._created_directories.clear()
        if failure is not None:
            raise failure
        return removed_count, len(self._replaced_paths)

    @property
    def replaced_count(self) -> int:
        """
        How many files that were there before the export has replaced so far.

        Returns
        -------
        int
            Replaced files, each counted once.
        """
        return len(self._replaced_paths)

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

        A file that was not there before is noted for ``remove_created``. An error naming the partial file is made to
        name the target.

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
        # A symbolic link stays while the file it points to is replaced.
        real_target: Path = Path(os.path.realpath(self._written_place_of(target)))
        partial: Path = real_target.with_name(f".{uuid4().hex}.partial{real_target.suffix}")
        try:
            self.make_directory(real_target.parent)
            yield partial
            is_replacing: bool = real_target.is_file()
            if is_replacing:
                partial.chmod(stat.S_IMODE(real_target.stat().st_mode))
            partial.replace(real_target)
            if not is_replacing:
                self._created_paths[real_target] = None
            elif real_target not in self._created_paths:
                self._replaced_paths.add(real_target)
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
        with tempfile.TemporaryDirectory(prefix=".ovir_export_", dir=self._written_place_of(directory)) as temporary:
            for complete in write(Path(temporary)):
                target: Path = directory / complete.relative_to(temporary)
                with self.writing(target) as partial:
                    # The target may be a link to another disk, to which a file cannot be renamed.
                    _ = shutil.move(complete, partial)
                written.append(target)
        return tuple(written)

    def _written_place_of(self, path: Path) -> Path:
        return path if self._staging is None else self._staging.place_of(path)

    def _identity_of(self, path: Path) -> str:
        directory: Path = path.parent
        if directory not in self._real_directories:
            self._real_directories[directory] = os.path.realpath(directory)
        return PictureNames.folded(os.path.join(self._real_directories[directory], path.name))
