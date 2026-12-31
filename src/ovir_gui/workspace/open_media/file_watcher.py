import logging
from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

from ...media import MediaItem, MediaStamp
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from ..scheduling.scheduled_call import ScheduledCall
from ..scheduling.task_scheduler import TaskScheduler
from ..working_state import WorkingState
from .file_readings import FileReadings

LOGGER: logging.Logger = logging.getLogger(__name__)


class OpenFileWatcher:
    """
    Notices open files that are replaced on disk, whose results no longer apply.

    The files are read again off the owning thread ``INTERVAL_SECONDS`` after the previous reading ended. A file that
    cannot be reached, e.g. on a disconnected drive, keeps its last known stamp, so its results stay as they are.
    """

    INTERVAL_SECONDS: ClassVar[float] = 5.0

    def __init__(
        self,
        scheduler: TaskScheduler,
        working: WorkingState,
        notifier: StatusNotifier,
        on_changed: Callable[[frozenset[Path]], None],
    ) -> None:
        """
        Prepare the watcher; nothing is read before ``start``.

        Parameters
        ----------
        scheduler : TaskScheduler
            Thread owning the workspace, reading the files elsewhere.
        working : WorkingState
            Open media, receiving the stamps and the changed videos.
        notifier : StatusNotifier
            Views told when files changed.
        on_changed : Callable[[frozenset[Path]], None]
            Called with the replaced files, e.g. to recognize them again; also called, possibly with none, after
            files were opened.
        """
        self._scheduler: TaskScheduler = scheduler
        self._working: WorkingState = working
        self._notifier: StatusNotifier = notifier
        self._on_changed: Callable[[frozenset[Path]], None] = on_changed
        # Apart from the stamps of the working state, which also follow the pictures being recognized.
        self._read_stamps: dict[Path, MediaStamp] = {}
        self._next_reading: ScheduledCall | None = None
        self._is_running: bool = False

    def start(self) -> None:
        """Read the open files now and again until ``stop``."""
        if self._is_running:
            return
        self._is_running = True
        self._read()

    def stop(self) -> None:
        """Read nothing any more; a reading under way changes nothing."""
        self._is_running = False
        if self._next_reading is not None:
            self._next_reading.cancel()
            self._next_reading = None

    def _read(self) -> None:
        self._next_reading = None
        items: tuple[MediaItem, ...] = self._working.items_of_all_tasks()
        known: dict[Path, MediaStamp] = dict(self._read_stamps)
        self._scheduler.run_blocking(
            lambda: FileReadings.from_media_items(items, known), self._on_read, self._on_failed
        )

    def _on_read(self, readings: FileReadings) -> None:
        if not self._is_running:
            return
        self._read_later()
        known: dict[Path, MediaStamp] = self._working.file_stamps
        changed: frozenset[Path] = frozenset(
            path
            for path, stamp in readings.stamps.items()
            if self._read_stamps.get(path, stamp) != stamp or known.get(path, stamp) != stamp
        )
        # A file opened again may have been replaced while it was closed.
        is_any_new: bool = not self._read_stamps.keys() >= readings.stamps.keys()
        self._read_stamps.update(readings.stamps)
        known.update(readings.stamps)
        for item in readings.reopened:
            self._working.replace_item(item)
        if changed or is_any_new:
            self._on_changed(changed)
            self._notifier.changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)

    def _on_failed(self, error: Exception) -> None:
        LOGGER.warning("Reading the open files again failed.", exc_info=error)
        if self._is_running:
            self._read_later()

    def _read_later(self) -> None:
        self._next_reading = self._scheduler.call_later(self.INTERVAL_SECONDS, self._read)
