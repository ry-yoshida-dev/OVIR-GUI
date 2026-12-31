from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path

from ...storage import PlaybackStore, UploadStore
from ...wording import CountedNoun
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from ..saved_results import SavedResults
from .upload_selection import UploadSelection


class ClosedUploads:
    """
    Uploaded files that no task has open, which can be deleted with their results to free the room they take.

    A file counts as open while any task has it open, the remembered media of tasks not shown yet included. Deleting
    files that undoing or redoing could open again forgets the undo and redo steps of opening and closing files, so a
    deleted file is never brought back. Finding and deleting the files reads and writes the disk, so they run off the
    owning thread; choosing what to keep and forgetting results and steps run on it.
    """

    def __init__(
        self,
        uploads: UploadStore,
        playback: PlaybackStore,
        saved_results: SavedResults,
        notifier: StatusNotifier,
        kept_paths: Callable[[], frozenset[Path]],
        restorable_paths: Callable[[], frozenset[Path]],
        forget_steps_on: Callable[[Iterable[Path]], None],
    ) -> None:
        """
        Connect the deletion to the stores of the files and their results.

        Parameters
        ----------
        uploads : UploadStore
            Folder of the uploaded files.
        playback : PlaybackStore
            Folder of the playable copies, deleted with their videos.
        saved_results : SavedResults
            Forgets the results of the deleted files.
        notifier : StatusNotifier
            Views told about the deletion.
        kept_paths : Callable[[], frozenset[Path]]
            Files that count as open.
        restorable_paths : Callable[[], frozenset[Path]]
            Files that undoing or redoing opens or closes.
        forget_steps_on : Callable[[Iterable[Path]], None]
            Forgets the undo and redo steps of opening and closing files if any opens or closes one of the files.
        """
        self._uploads: UploadStore = uploads
        self._playback: PlaybackStore = playback
        self._saved_results: SavedResults = saved_results
        self._notifier: StatusNotifier = notifier
        self._kept_paths: Callable[[], frozenset[Path]] = kept_paths
        self._restorable_paths: Callable[[], frozenset[Path]] = restorable_paths
        self._forget_steps_on: Callable[[Iterable[Path]], None] = forget_steps_on

    def open_paths(self) -> tuple[frozenset[Path], frozenset[Path]]:
        """
        Files that count as open now and those undoing or redoing opens or closes, on the owning thread.

        Returns
        -------
        tuple[frozenset[Path], frozenset[Path]]
            Files open in any task, then those of the undo and redo steps.
        """
        return self._kept_paths(), self._restorable_paths()

    def find(self, kept_paths: frozenset[Path], restorable_paths: frozenset[Path]) -> UploadSelection:
        """
        Find the uploaded files that are not kept, off the owning thread.

        Parameters
        ----------
        kept_paths : frozenset[Path]
            Files that count as open, from ``open_paths``.
        restorable_paths : frozenset[Path]
            Files that undoing or redoing opens or closes, from ``open_paths``.

        Returns
        -------
        UploadSelection
            Closed uploads and their total size.

        Raises
        ------
        OSError
            If the folder of the uploads cannot be read.
        """
        paths: tuple[Path, ...] = tuple(path for path in self._uploads.stored_files() if path not in kept_paths)
        return UploadSelection(
            paths, sum(path.stat().st_size for path in paths), not restorable_paths.isdisjoint(paths)
        )

    def forget(self, selection: UploadSelection) -> UploadSelection:
        """
        Forget every model's results on the picked files and the steps opening them again, on the owning thread.

        A file opened again since ``find`` picked it, e.g. by uploading it once more, is left out and kept.

        Parameters
        ----------
        selection : UploadSelection
            Files about to be deleted, from ``find``.

        Returns
        -------
        UploadSelection
            Picked files still closed, the ones to delete; its ``byte_count`` stays the one ``find`` measured.
        """
        kept_paths: frozenset[Path] = self._kept_paths()
        selection = replace(selection, paths=tuple(path for path in selection.paths if path not in kept_paths))
        self._forget_steps_on(selection.paths)
        if self._saved_results.forget_media(selection.paths):
            self._notifier.changed(WorkspaceTopic.RESULTS)
        return selection

    def delete(self, selection: UploadSelection) -> None:
        """
        Delete the picked files and their playable copies, off the owning thread.

        Parameters
        ----------
        selection : UploadSelection
            Files to delete.

        Raises
        ------
        OSError
            If a file cannot be deleted.
        """
        for path in selection.paths:
            self._playback.discard(path)
        self._uploads.delete(selection.paths)

    def report(self, selection: UploadSelection) -> None:
        """
        Tell the views how many files were deleted.

        Parameters
        ----------
        selection : UploadSelection
            Deleted files.
        """
        self._notifier.inform(f"Deleted {CountedNoun('closed upload').format_count(len(selection.paths))}.")
