from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from ...media import FrameKey, MediaCollection, MediaItem
from ...results import RecognitionTask
from ...storage import RestoredMedia, SessionMedia
from ...wording import CountedNoun
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from ..recognition.settings import RecognitionSettings
from ..saved_results import SavedResults
from ..scheduling.task_scheduler import TaskScheduler
from ..session_mapper import SessionMapper
from ..step_history import StepHistory
from ..working_state import WorkingState
from .addition import OpenedMedia
from .media_change import MediaChange
from .task import TaskMedia


class MediaList:
    """
    Opens and closes the images and videos of the current task.

    Files are found and read off the owning thread, so a large or slow folder never holds up the other requests; they
    are added on the owning thread afterwards, unless the task changed meanwhile. Opening and closing files can be
    undone and redone while the task stays the same.
    """

    def __init__(
        self,
        scheduler: TaskScheduler,
        working: WorkingState,
        settings: RecognitionSettings,
        session: SessionMapper,
        notifier: StatusNotifier,
        saved_results: SavedResults,
        show: Callable[[Path, int | None], None],
        resume_background: Callable[[], None],
        media_changed: Callable[[], None],
        media_released: Callable[[dict[RecognitionTask, frozenset[Path]]], None],
    ) -> None:
        """
        Connect the list to the open media and to what follows their changes.

        Parameters
        ----------
        scheduler : TaskScheduler
            Thread owning the workspace, which also reads the files off it.
        working : WorkingState
            Open media and shown picture.
        settings : RecognitionSettings
            Current task.
        session : SessionMapper
            Remembered media of each task, saved after every change.
        notifier : StatusNotifier
            Views told about added and closed files.
        saved_results : SavedResults
            Saved results, read together with the files.
        show : Callable[[Path, int | None], None]
            Shows an open file at a frame, as ``Workspace.show`` does.
        resume_background : Callable[[], None]
            Lets background recognition continue with the added files.
        media_changed : Callable[[], None]
            Saves the session, tells the views the state and results changed and restarts background recognition, after
            files were closed or an opening or closing was undone or redone.
        media_released : Callable[[dict[RecognitionTask, frozenset[Path]]], None]
            Told, after every recorded opening or closing, the files of each task that are open or can be brought back
            by undoing or redoing, so that what is kept for undoing on other files is dropped.
        """
        self._scheduler: TaskScheduler = scheduler
        self._working: WorkingState = working
        self._settings: RecognitionSettings = settings
        self._session: SessionMapper = session
        self._notifier: StatusNotifier = notifier
        self._saved_results: SavedResults = saved_results
        self._show: Callable[[Path, int | None], None] = show
        self._resume_background: Callable[[], None] = resume_background
        self._media_changed: Callable[[], None] = media_changed
        self._media_released: Callable[[dict[RecognitionTask, frozenset[Path]]], None] = media_released
        self._history: StepHistory[MediaChange] = StepHistory()
        self._opening_count: int = 0
        self._opening_waiters: list[Callable[[], None]] = []
        self._restoring_tasks: set[RecognitionTask] = set()

    def open_paths(
        self,
        paths: Iterable[Path],
        is_first_shown: bool = True,
        is_undoable: bool = True,
        is_permitted: Callable[[Path], bool] = lambda path: True,
        on_opened: Callable[[OpenedMedia], None] = lambda opened: None,
    ) -> None:
        """
        Add image and video files, or every one inside directories, to the open media.

        ``when_opened`` tells when they are added.

        Parameters
        ----------
        paths : Iterable[Path]
            Files and directories.
        is_first_shown : bool, optional
            Whether the first added file is shown; otherwise only when nothing was shown.
        is_undoable : bool, optional
            Whether the opening can be undone; False for files opened at start rather than by the user.
        is_permitted : Callable[[Path], bool], optional
            Whether a file found in the directories may be opened, given its path with every symbolic link followed;
            called on another thread.
        on_opened : Callable[[OpenedMedia], None], optional
            Told on the owning thread which files were added and what could not be opened.
        """

        def add(opened: OpenedMedia) -> None:
            self._add_opened(opened, is_first_shown, is_undoable)
            on_opened(opened)

        self._open_in_background(tuple(paths), add, is_permitted=is_permitted)

    def when_opened(self, callback: Callable[[], None]) -> None:
        """
        Run a callback on the owning thread once every file being opened has been added; at once when none is.

        Parameters
        ----------
        callback : Callable[[], None]
            Work to run.
        """
        if self._opening_count == 0:
            callback()
            return
        self._opening_waiters.append(callback)

    def restore_session(self) -> None:
        """
        Open the media the current task had open in the last session again and show the picture shown then.

        Missing files are skipped. Files out of reach, such as those on a disconnected drive, stay remembered until
        the user opens or closes files, so they are opened once the task is shown again or in the next session. Does
        nothing once the task's remembered media were opened, or while they are being opened; they stay remembered
        until they are added, so switching tasks meanwhile or quitting loses none.
        """
        task: RecognitionTask = self._settings.task
        remembered: SessionMedia | None = self._session.unopened_media(task)
        if remembered is None or task in self._restoring_tasks:
            return
        if not remembered.paths:
            self._session.keep_unopened_media(task)
            return
        self._restoring_tasks.add(task)
        self._open_in_background(
            remembered.paths,
            lambda opened: self._add_remembered(task, remembered, opened),
            lambda: self._restoring_tasks.discard(task),
        )

    def close(self, paths: Iterable[Path]) -> None:
        """
        Close files, keeping their stored results; when the shown file is closed, the next remaining one is shown.

        Parameters
        ----------
        paths : Iterable[Path]
            Open files to close; others are ignored.
        """
        closed: frozenset[Path] = frozenset(paths) & frozenset(self._working.media)
        if not closed:
            return
        current: FrameKey | None = self._working.current_key
        removed: tuple[tuple[int, MediaItem], ...] = tuple(
            (position, item) for position, item in enumerate(self._working.media.values()) if item.path in closed
        )
        if current is not None and current.path in closed:
            following: Path | None = self._working.next_remaining_path(closed)
            self._working.show_key(None if following is None else self._working.media[following].key_at(0))
        for path in closed:
            del self._working.media[path]
        description: str = f"closing {CountedNoun('file').format_count(len(closed))}"
        self._record(MediaChange(description, (), removed, current, self._working.current_key))
        self._notifier.inform(f"Closed {CountedNoun('file').format_count(len(closed))}.")
        self._media_changed()

    @property
    def undo_description(self) -> str | None:
        """What undoing would take back, such as ``closing 3 files``; ``None`` when there is nothing to undo."""
        return self._history.undo_description(self._settings.task)

    @property
    def redo_description(self) -> str | None:
        """What redoing would apply again; ``None`` when there is nothing to redo."""
        return self._history.redo_description(self._settings.task)

    @property
    def restorable_paths(self) -> frozenset[Path]:
        """Files of the current task that undoing or redoing opens or closes, whether or not they are open now."""
        return frozenset[Path]().union(*(change.paths for change in self._history.steps(self._settings.task)))

    def forget_steps_on(self, paths: Iterable[Path]) -> None:
        """
        Forget every undo and redo step once any of them opens or closes one of the files, e.g. before they are deleted.

        Parameters
        ----------
        paths : Iterable[Path]
            Files that must not be opened again.
        """
        if self.restorable_paths.isdisjoint(paths):
            return
        self._history.clear()
        self._notifier.changed(WorkspaceTopic.STATE)

    def undo(self) -> None:
        """
        Take back the last opening or closing of files of the current task.

        Closed files return to their positions in the list, and the picture shown before is shown again unless another
        one was chosen since.

        Raises
        ------
        IndexError
            If there is nothing to undo.
        """
        change: MediaChange = self._history.take_undo(self._settings.task)
        self._apply(change.reversed())
        self._notifier.inform(f"Undid {change.description}.")
        self._media_changed()

    def redo(self) -> None:
        """
        Apply the last undone opening or closing of files of the current task again.

        Raises
        ------
        IndexError
            If there is nothing to redo.
        """
        change: MediaChange = self._history.take_redo(self._settings.task)
        self._apply(change)
        self._notifier.inform(f"Redid {change.description}.")
        self._media_changed()

    def _apply(self, change: MediaChange) -> None:
        items: list[MediaItem] = change.applied_to(list(self._working.media.values()))
        self._working.media.clear()
        self._working.media.update((item.path, item) for item in items)
        current: FrameKey | None = self._working.current_key
        is_current_open: bool = current is not None and current.path in self._working.media
        if is_current_open and current != change.shown_before:
            return
        target: FrameKey | None = change.shown_after
        if target is None or target.path not in self._working.media:
            target = current if is_current_open else None
        if target is None and items:
            target = items[0].key_at(0)
        if target != current:
            self._working.show_key(target)

    def _record(self, change: MediaChange) -> None:
        if self._settings.task not in self._restoring_tasks:
            self._session.keep_unopened_media(self._settings.task)
        self._history.record(self._settings.task, change)
        self._media_released(self._reachable_paths())

    def _reachable_paths(self) -> dict[RecognitionTask, frozenset[Path]]:
        reachable: dict[RecognitionTask, frozenset[Path]] = {}
        for task in RecognitionTask:
            parked: TaskMedia | None = self._working.parked_media.get(task)
            open_paths: Iterable[Path] = (
                self._working.media if task is self._settings.task else () if parked is None else parked.media
            )
            reachable[task] = frozenset(open_paths).union(*(change.paths for change in self._history.steps(task)))
        return reachable

    def _add_remembered(self, task: RecognitionTask, remembered: SessionMedia, opened: OpenedMedia) -> None:
        self._session.keep_unopened_media(task, opened.unreachable_paths)
        if len(opened.unreachable_paths) == len(remembered.paths):
            files: str = CountedNoun("file").format_count(len(remembered.paths))
            self._notifier.inform(
                f"The {files} of the last session cannot be reached now; "
                + "connect the drive and start again to open them.",
                is_warning=True,
            )
            return
        if opened.missing_count == len(remembered.paths):
            self._notifier.inform(
                "The file of the last session does not exist any more."
                if opened.missing_count == 1
                else f"None of the {opened.missing_count} files of the last session exist any more.",
                is_warning=True,
            )
            return
        added: list[MediaItem] = self._add(opened.items, True)
        if remembered.current_path is not None and remembered.current_path in self._working.media:
            self._show(remembered.current_path, remembered.current_frame_index)
        missing_note: str = f" ({opened.missing_count} missing skipped)" if opened.missing_count else ""
        self._notifier.inform(
            f"Restored {CountedNoun('file').format_count(len(added))} of the last session{missing_note}"
            + f"{self._unreadable_note(opened)}.",
            is_warning=self._is_any_left_out(opened),
        )

    def _open_in_background(
        self,
        paths: Sequence[Path],
        add: Callable[[OpenedMedia], None],
        settled: Callable[[], None] = lambda: None,
        is_permitted: Callable[[Path], bool] = lambda path: True,
    ) -> None:
        task: RecognitionTask = self._settings.task
        known_paths: frozenset[Path] = frozenset(self._working.media)
        self._opening_count += 1
        self._scheduler.run_blocking(
            lambda: self._read(paths, known_paths, is_permitted),
            lambda read: self._finish_opening(lambda: self._add_if_task_kept(task, *read, add), settled),
            lambda error: self._finish_opening(
                lambda: self._notifier.inform(f"Could not open the files: {error}", is_warning=True), settled
            ),
        )

    def _read(
        self, paths: Sequence[Path], known_paths: frozenset[Path], is_permitted: Callable[[Path], bool]
    ) -> tuple[OpenedMedia, RestoredMedia]:
        opened: OpenedMedia = OpenedMedia.read(paths, known_paths, is_permitted)
        return opened, self._saved_results.read(item.path for item in opened.items)

    def _add_if_task_kept(
        self, task: RecognitionTask, opened: OpenedMedia, restored: RestoredMedia, add: Callable[[OpenedMedia], None]
    ) -> None:
        if task is not self._settings.task:
            self._notifier.inform(
                f"Files opened for {task.value} were not added, as the task changed meanwhile.", is_warning=True
            )
            return
        self._saved_results.restore(restored, [item.path for item in opened.items])
        add(opened)

    def _finish_opening(self, apply: Callable[[], None], settled: Callable[[], None]) -> None:
        try:
            settled()
            apply()
        finally:
            self._opening_count -= 1
            if self._opening_count == 0:
                waiters: list[Callable[[], None]] = self._opening_waiters
                self._opening_waiters = []
                for waiter in waiters:
                    waiter()

    def _add_opened(self, opened: OpenedMedia, is_first_shown: bool, is_undoable: bool) -> None:
        collection: MediaCollection = opened.collection
        missing_note: str = f" ({opened.missing_count} not found)" if opened.missing_count else ""
        added: list[MediaItem] = self._add(opened.items, is_first_shown, is_undoable)
        if not added and not opened.unreadable:
            self._notifier.inform(
                collection.describe(f"No new images or videos found{missing_note}"),
                is_warning=self._is_any_left_out(opened),
            )
            return
        headline: str = f"{self._headline(added)}{self._unreadable_note(opened)}{missing_note}"
        self._notifier.inform(collection.describe(headline), is_warning=self._is_any_left_out(opened))

    def _add(self, items: Sequence[MediaItem], is_first_shown: bool, is_recorded: bool = False) -> list[MediaItem]:
        added: list[MediaItem] = [item for item in items if item.path not in self._working.media]
        if not added:
            return added
        shown_before: FrameKey | None = self._working.current_key
        first_position: int = len(self._working.media)
        for item in added:
            self._working.media[item.path] = item
        if is_first_shown or self._working.current_key is None:
            self._working.show_key(added[0].key_at(0))
        if is_recorded:
            description: str = f"opening {CountedNoun('file').format_count(len(added))}"
            positioned: tuple[tuple[int, MediaItem], ...] = tuple(enumerate(added, first_position))
            self._record(MediaChange(description, positioned, (), shown_before, self._working.current_key))
        self._session.save()
        self._notifier.changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)
        self._resume_background()
        return added

    @staticmethod
    def _is_any_left_out(opened: OpenedMedia) -> bool:
        return opened.missing_count > 0 or bool(opened.unreadable) or opened.collection.left_out_count > 0

    @staticmethod
    def _unreadable_note(opened: OpenedMedia) -> str:
        return f"; could not open {', '.join(opened.unreadable)}" if opened.unreadable else ""

    @staticmethod
    def _headline(added: Sequence[MediaItem]) -> str:
        video_count: int = sum(1 for item in added if item.is_video)
        image_count: int = len(added) - video_count
        parts: list[str] = []
        if image_count:
            parts.append(CountedNoun("image").format_count(image_count))
        if video_count:
            parts.append(CountedNoun("video").format_count(video_count))
        return f"Added {' and '.join(parts)}" if parts else "Added nothing"
