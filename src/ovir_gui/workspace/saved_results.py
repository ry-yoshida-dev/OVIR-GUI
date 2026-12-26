import logging
from collections.abc import Collection, Iterable
from pathlib import Path

from ..inference import ModelProfile
from ..result_library import ResultCatalog, ResultLibrary
from ..storage import RestoredMedia, ResultsSnapshot, ResultsStore, SetAsideParts
from ..wording import CountedNoun
from .messages.status_notifier import StatusNotifier
from .scheduling.deferred_save import DeferredSave

LOGGER: logging.Logger = logging.getLogger(__name__)


class SavedResults:
    """
    Connects the live results to those saved on disk: read when a media file is opened, deleted when forgotten.

    The results of a file are read once, off the owning thread together with the file, and stay in memory from then on,
    so closing the file and opening it again shows them as they were left. Results that could not be read for now are
    read when their file is opened again.
    """

    def __init__(
        self,
        store: ResultsStore,
        library: ResultLibrary,
        results_save: DeferredSave[ResultsSnapshot],
        notifier: StatusNotifier,
    ) -> None:
        """
        Connect the saved results to the live ones.

        Parameters
        ----------
        store : ResultsStore
            Saved results.
        library : ResultLibrary
            Live results of every profile.
        results_save : DeferredSave[ResultsSnapshot]
            Writes the results once some were forgotten.
        notifier : StatusNotifier
            Views told about damaged results.
        """
        self._store: ResultsStore = store
        self._library: ResultLibrary = library
        self._results_save: DeferredSave[ResultsSnapshot] = results_save
        self._notifier: StatusNotifier = notifier
        self._restored_paths: set[Path] = set()

    def read(self, paths: Iterable[Path]) -> RestoredMedia:
        """
        Read the saved results of files being opened, off the owning thread.

        Parameters
        ----------
        paths : Iterable[Path]
            Files being opened; those whose results are in memory are skipped.

        Returns
        -------
        RestoredMedia
            Results for ``restore``; none when the folder of the results cannot be used, so the files open anyway.
        """
        new_paths: frozenset[Path] = frozenset(path for path in paths if path not in self._restored_paths)
        try:
            return self._store.read_media(new_paths)
        except OSError:
            LOGGER.exception("Could not read the saved results of the opened files")
            return RestoredMedia({}, None, new_paths)

    def restore(self, restored: RestoredMedia, paths: Collection[Path]) -> None:
        """
        Add the results read of opened files to the live ones, on the owning thread.

        Parameters
        ----------
        restored : RestoredMedia
            Results from ``read``.
        paths : Collection[Path]
            Files they were read of; one whose results came into memory meanwhile keeps those.
        """
        new_paths: set[Path] = set(paths) - self._restored_paths
        self._restored_paths |= new_paths - restored.unread_paths
        for profile, pictures in restored.pictures.items():
            if profile in self._library:
                # A file whose results could not be read when it was opened may have newer ones by now.
                catalog: ResultCatalog = self._library.catalog_of(profile)
                self._library.restore(
                    profile,
                    [
                        (frame_key, stored)
                        for frame_key, stored in pictures
                        if frame_key.path in new_paths and frame_key not in catalog
                    ],
                )
        if restored.unread_paths:
            files: str = CountedNoun("file").of(len(restored.unread_paths))
            self._notifier.inform(
                f"The saved results of {files} could not be read, as another program may be using them. They were "
                + "kept; close and open the files again to show them.",
                is_warning=True,
            )
        if restored.set_aside_parts is not None:
            self._report_damaged(restored.set_aside_parts)

    def forget_media(self, paths: Collection[Path]) -> bool:
        """
        Forget every model's results on files, those that were never opened in this run included.

        Parameters
        ----------
        paths : Collection[Path]
            Files whose results are deleted by the next save, which is scheduled.

        Returns
        -------
        bool
            Whether live results were forgotten.
        """
        if not paths:
            return False
        is_changed: bool = False
        for profile in self._library.profiles:
            for path in paths:
                is_changed = self._library.catalog_of(profile).remove_media(path) or is_changed
        self._store.forget_media(paths)
        self._results_save.schedule()
        return is_changed

    def forget_profiles(self, profiles: Collection[ModelProfile]) -> None:
        """
        Forget the results of several profiles on every file, opened in this run or not.

        Parameters
        ----------
        profiles : Collection[ModelProfile]
            Profiles whose results are deleted by the next save, which is scheduled.
        """
        for profile in profiles:
            self._library.remove(profile)
        self._store.forget_profiles(profiles)
        self._results_save.schedule()

    def _report_damaged(self, damaged: SetAsideParts) -> None:
        count: int = len(damaged.part_paths)
        self._notifier.inform(
            f"{count} damaged {'file' if count == 1 else 'files'} of saved results could not be restored; "
            + "infer the pictures without results again. "
            + f"The damaged files were moved to {damaged.directory.name}.",
            is_warning=True,
        )
