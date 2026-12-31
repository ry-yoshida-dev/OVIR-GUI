from collections.abc import Callable
from itertools import count
from pathlib import Path

from ...storage import ResultsStore, SavedMedia
from ...wording import CountedNoun
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from ..saved_results import SavedResults
from .missing_selection import MissingFileSelection


class MissingFileResults:
    """
    Saved results of media files that no longer exist, which can be deleted to free the room they take.

    A file on a drive that is not connected cannot be told from a deleted one, so nothing is deleted without the user
    having seen what was found, and only what was found then is deleted. Files any task has open are left out, and so
    are those that cannot be looked for, e.g. in a folder this user may not enter.
    """

    def __init__(
        self,
        store: ResultsStore,
        saved_results: SavedResults,
        notifier: StatusNotifier,
        kept_paths: Callable[[], frozenset[Path]],
    ) -> None:
        """
        Connect the deletion to the saved results.

        Parameters
        ----------
        store : ResultsStore
            Saved results, listed off the owning thread.
        saved_results : SavedResults
            Forgets the results.
        notifier : StatusNotifier
            Views told about the deletion.
        kept_paths : Callable[[], frozenset[Path]]
            Files that count as open.
        """
        self._store: ResultsStore = store
        self._saved_results: SavedResults = saved_results
        self._notifier: StatusNotifier = notifier
        self._kept_paths: Callable[[], frozenset[Path]] = kept_paths
        self._serials: count[int] = count(1)
        self._found: MissingFileSelection | None = None

    def open_paths(self) -> frozenset[Path]:
        """
        Files that count as open now, on the owning thread.

        Returns
        -------
        frozenset[Path]
            Files open in any task.
        """
        return self._kept_paths()

    def find(self, kept_paths: frozenset[Path]) -> MissingFileSelection:
        """
        Find the files with saved results that no longer exist, off the owning thread.

        Parameters
        ----------
        kept_paths : frozenset[Path]
            Files that count as open, from ``open_paths``.

        Returns
        -------
        MissingFileSelection
            Missing files and the room their results take.

        Raises
        ------
        OSError
            If the saved results cannot be listed.
        """
        missing: list[SavedMedia] = [
            media
            for media in self._store.saved_media()
            if media.path not in kept_paths and self._is_missing(media.path)
        ]
        found: MissingFileSelection = MissingFileSelection(
            next(self._serials), tuple(media.path for media in missing), sum(media.byte_count for media in missing)
        )
        self._found = found
        return found

    def found(self, serial: int) -> MissingFileSelection:
        """
        Look up what the user was asked about.

        Parameters
        ----------
        serial : int
            ``MissingFileSelection.serial`` of the last ``find``.

        Returns
        -------
        MissingFileSelection
            Files found then.

        Raises
        ------
        ValueError
            If the files were looked for again since, or the results were deleted already.
        """
        if self._found is None or self._found.serial != serial:
            raise ValueError("The missing files were looked for again meanwhile; choose the command again.")
        return self._found

    @staticmethod
    def still_missing(selection: MissingFileSelection) -> tuple[Path, ...]:
        """
        Leave out the files that are back, e.g. on a drive connected since, off the owning thread.

        Parameters
        ----------
        selection : MissingFileSelection
            Files from ``found``.

        Returns
        -------
        tuple[Path, ...]
            Files that still do not exist.
        """
        return tuple(path for path in selection.paths if MissingFileResults._is_missing(path))

    @staticmethod
    def _is_missing(path: Path) -> bool:
        try:
            return not path.exists()
        except OSError:
            return False

    def forget(self, paths: tuple[Path, ...]) -> None:
        """
        Delete the results of missing files, on the owning thread; a file opened meanwhile keeps its results.

        Parameters
        ----------
        paths : tuple[Path, ...]
            Files from ``still_missing``.
        """
        self._found = None
        kept_paths: frozenset[Path] = self._kept_paths()
        forgotten: tuple[Path, ...] = tuple(path for path in paths if path not in kept_paths)
        if self._saved_results.forget_media(forgotten):
            self._notifier.changed(WorkspaceTopic.RESULTS)
        self._notifier.inform(f"Deleted the findings on {CountedNoun('missing file').format_count(len(forgotten))}.")
