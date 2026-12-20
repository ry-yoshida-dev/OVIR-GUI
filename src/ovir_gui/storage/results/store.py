from datetime import datetime
from pathlib import Path
from typing import ClassVar

from ...result_library import ResultLibrary
from .archive import ResultsArchive
from .capture import ResultsCapture
from .folder import ResultsFolder
from .manifest_reader import ResultsManifestReader
from .snapshot import ResultsSnapshot


class ResultsStore:
    """
    Results of a data directory, kept in the folder ``results``.

    Every result is written with the stamp its media file had when the picture was read, so saving drops no result,
    even while a drive is disconnected; loading leaves out the results of files changed since. Results saved by
    earlier versions in the single archive ``results.ovirresults`` are loaded when the folder holds none, and the first
    save moves them into the folder and deletes the archive.
    """

    DIRECTORY_NAME: ClassVar[str] = "results"
    EARLIER_FILE_NAME: ClassVar[str] = "results.ovirresults"

    def __init__(self, root_directory: Path) -> None:
        """
        Keep the results of a data directory.

        Parameters
        ----------
        root_directory : Path
            Data directory holding the results.
        """
        self._folder: ResultsFolder = ResultsFolder(root_directory / self.DIRECTORY_NAME)
        self._earlier_archive: ResultsArchive = ResultsArchive(root_directory / self.EARLIER_FILE_NAME)
        self._capture: ResultsCapture = ResultsCapture()

    @property
    def path(self) -> Path:
        """
        Folder holding the results.

        Returns
        -------
        Path
            Folder path, whether or not it exists.
        """
        return self._folder.directory

    @property
    def earlier_archive_path(self) -> Path:
        """
        Single archive of the results saved by earlier versions.

        Returns
        -------
        Path
            Archive path, whether or not it exists.
        """
        return self._earlier_archive.path

    def load(self) -> ResultLibrary:
        """
        Read the saved results.

        Returns
        -------
        ResultLibrary
            Saved results, or an empty library when nothing is saved.

        Raises
        ------
        OSError
            If the results cannot be read.
        ValueError
            If the results are invalid.
        """
        if self._folder.is_saved:
            return self._folder.load()
        if self._earlier_archive.path.is_file():
            return self._earlier_archive.read_with(
                lambda manifest, mask_bits: ResultsManifestReader().read(manifest, mask_bits)
            )
        return ResultLibrary()

    def set_aside(self) -> Path:
        """
        Rename results that could not be loaded, so the next save does not overwrite them.

        The folder is renamed when it holds saved results, together with an archive of an earlier version left beside
        it, so that the archive is not loaded in its place; otherwise the archive is renamed.

        Returns
        -------
        Path
            New name of what was loaded, ``<name>.unreadable-<time>``.

        Raises
        ------
        OSError
            If the results cannot be renamed.
        """
        archive_path: Path = self._earlier_archive.path
        if not self._folder.is_saved:
            return archive_path.rename(self._unreadable_path_of(archive_path))
        kept_path: Path = self._folder.set_aside()
        if archive_path.is_file():
            _ = archive_path.rename(self._unreadable_path_of(archive_path))
        return kept_path

    def snapshot(self, library: ResultLibrary) -> ResultsSnapshot:
        """
        Capture the results for writing; call on the thread owning them.

        Only what changed since the previous capture is collected again, so this stays quick however many results
        are stored.

        Parameters
        ----------
        library : ResultLibrary
            Results to save.

        Returns
        -------
        ResultsSnapshot
            Detached copy ready for ``write``.
        """
        return self._capture.capture(library)

    def write(self, snapshot: ResultsSnapshot) -> None:
        """
        Write what changed in a snapshot; safe on any thread.

        Parameters
        ----------
        snapshot : ResultsSnapshot
            Captured results.

        Raises
        ------
        OSError
            If the results cannot be written.
        """
        self._folder.write(snapshot)
        self._earlier_archive.path.unlink(missing_ok=True)

    @staticmethod
    def _unreadable_path_of(path: Path) -> Path:
        return path.with_name(f"{path.name}.unreadable-{datetime.now().strftime(ResultsFolder.UNREADABLE_TIME_FORMAT)}")
