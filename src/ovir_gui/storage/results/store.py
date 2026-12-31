from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from ...inference import ModelProfile
from ...result_library import ResultLibrary
from ..files.unreadable_file_namer import UnreadableFileNamer
from .archive import ResultsArchive
from .capturer import ResultsCapturer
from .folder import ResultsFolder
from .manifest_reader import ResultsManifestReader
from .restored_media import RestoredMedia
from .saved_media import SavedMedia
from .set_aside_parts import SetAsideParts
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
        self._capturer: ResultsCapturer = ResultsCapturer()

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
    def set_aside_parts(self) -> SetAsideParts | None:
        """
        Damaged files the last ``load`` left out, keeping them beside the results.

        Returns
        -------
        SetAsideParts | None
            ``None`` when everything saved was read.
        """
        return self._folder.set_aside_parts

    def load(self) -> ResultLibrary:
        """
        Read all of the saved results at once, leaving out damaged files of single pictures or runs of video frames.

        Returns
        -------
        ResultLibrary
            Saved results, or an empty library when nothing is saved.

        Raises
        ------
        OSError
            If the results cannot be read as a whole.
        ValueError
            If the results are invalid.
        """
        if self._folder.is_saved:
            return self._folder.load()
        if self._earlier_archive.path.is_file():
            return self._earlier_archive.read_with(
                lambda manifest, mask_bits: ResultsManifestReader().read(manifest, mask_bits)
            )
        if self._folder.is_index_missing:
            raise ValueError(f"{self._folder.directory} holds results without their index {ResultsFolder.INDEX_NAME}")
        return ResultLibrary()

    def load_profiles(self) -> ResultLibrary:
        """
        Read the profiles of the saved results; ``read_media`` reads the results as their media files are opened.

        Returns
        -------
        ResultLibrary
            Profiles without results, an empty library when nothing is saved, or every result of an archive of an
            earlier version, which cannot be read in parts.

        Raises
        ------
        OSError
            If the profiles cannot be read.
        ValueError
            If the profiles are invalid.
        """
        return self._folder.load_profiles() if self._folder.is_saved else self.load()

    def read_media(self, paths: Iterable[Path]) -> RestoredMedia:
        """
        Read the saved results of media files being opened, once per file taken over; safe on any thread.

        Parameters
        ----------
        paths : Iterable[Path]
            Media files being opened.

        Returns
        -------
        RestoredMedia
            Results of the files unchanged since, the damaged files left out, and the media files whose results could
            not be read for now.
        """
        return self._folder.read_media(paths)

    def take_late_media(self) -> tuple[RestoredMedia, ...]:
        """
        Hand over what the last writes read of results that could not be read when their files were opened.

        Returns
        -------
        tuple[RestoredMedia, ...]
            Results to add to the live ones, and parts that were moved out unread; each is handed over once.
        """
        return self._folder.take_late_media()

    def forget_profiles(self, profiles: Iterable[ModelProfile]) -> None:
        """
        Have the next save delete the results of profiles that no opened file needed; call before scheduling it.

        Parameters
        ----------
        profiles : Iterable[ModelProfile]
            Profiles removed from the live results.
        """
        self._folder.forget_profiles(profiles)

    def forget_media(self, paths: Iterable[Path]) -> None:
        """
        Have the next save delete the results of media files that were not opened; call before scheduling it.

        Parameters
        ----------
        paths : Iterable[Path]
            Media files removed from the live results.
        """
        self._folder.forget_media(paths)

    def saved_media(self) -> tuple[SavedMedia, ...]:
        """
        List the media files with saved results; reads the disk, so it is called off the owning thread.

        Returns
        -------
        tuple[SavedMedia, ...]
            Media files, existing or not, with the room their results take.
        """
        return self._folder.saved_media()

    def set_aside(self) -> Path:
        """
        Rename results that could not be loaded, so the next save does not overwrite them.

        The folder is renamed when it holds saved results or lost its index, together with an archive of an earlier
        version left beside it, so that the archive is not loaded in its place; otherwise the archive is renamed.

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
        if not self._folder.is_saved and archive_path.is_file():
            return archive_path.rename(UnreadableFileNamer.get_kept_path(archive_path))
        kept_path: Path = self._folder.set_aside()
        if archive_path.is_file():
            _ = archive_path.rename(UnreadableFileNamer.get_kept_path(archive_path))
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
        return self._capturer.capture(library)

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
