import time
from collections.abc import Callable
from threading import Lock
from typing import ClassVar

from .scheduled_call import ScheduledCall
from .task_scheduler import TaskScheduler


class DeferredSaver[SnapshotT]:
    """
    Writes one piece of workspace state shortly after it changes, off the owning thread.

    Changes in quick succession are written once, ``delay_seconds`` after the last one, but no later than
    ``MAXIMUM_WAIT_SECONDS`` after the first, so a long run of changes loses little when the application is killed. A
    failed write is tried again after the same time, or sooner with the next change. The state is converted to a
    detached snapshot on the owning thread and written on another; a change arriving while a write runs is written
    right after it. Writes never overlap: ``save_now`` waits for a write running on another thread, and a snapshot
    older than one already written is skipped, so a late background write never replaces a newer file.
    """

    MAXIMUM_WAIT_SECONDS: ClassVar[float] = 30.0

    def __init__(
        self,
        scheduler: TaskScheduler,
        delay_seconds: float,
        snapshot: Callable[[], SnapshotT],
        write: Callable[[SnapshotT], None],
        on_failed: Callable[[Exception], None],
    ) -> None:
        """
        Start with nothing to write.

        Parameters
        ----------
        scheduler : TaskScheduler
            Thread owning the state.
        delay_seconds : float
            Quiet time after the last change before writing.
        snapshot : Callable[[], SnapshotT]
            Converts the state for writing; called on the owning thread.
        write : Callable[[SnapshotT], None]
            Writes a snapshot; called on another thread.
        on_failed : Callable[[Exception], None]
            Reports a failed write; called on the owning thread.
        """
        self._scheduler: TaskScheduler = scheduler
        self._delay_seconds: float = delay_seconds
        self._snapshot: Callable[[], SnapshotT] = snapshot
        self._write: Callable[[SnapshotT], None] = write
        self._on_failed: Callable[[Exception], None] = on_failed
        self._call: ScheduledCall | None = None
        self._latest_time: float | None = None
        self._is_running: bool = False
        self._is_requested: bool = False
        self._write_lock: Lock = Lock()
        self._taken_serial: int = 0
        self._written_serial: int = 0

    def schedule(self) -> None:
        """Write after the quiet time, postponing a write scheduled before up to the maximum wait."""
        now: float = time.monotonic()
        if self._latest_time is None:
            self._latest_time = now + self.MAXIMUM_WAIT_SECONDS
        self._write_after(min(self._delay_seconds, max(0.0, self._latest_time - now)))

    def save_soon(self) -> None:
        """Write now off the owning thread, or right after the running write."""
        self._cancel_scheduled()
        if self._is_running:
            self._is_requested = True
            return
        snapshot: SnapshotT = self._snapshot()
        serial: int = self._next_serial()
        self._is_running = True
        self._scheduler.run_blocking(
            lambda: self._write_unless_stale(snapshot, serial), self._on_written, self._on_write_failed
        )

    def save_now(self) -> None:
        """
        Write what is not saved yet on the calling thread, e.g. when the application quits.

        A write running on another thread is waited for; nothing is written when every change was saved.

        Raises
        ------
        OSError
            If the state cannot be written.
        """
        if self._call is None and not self._is_running:
            return
        self._cancel_scheduled()
        snapshot: SnapshotT = self._snapshot()
        self._write_unless_stale(snapshot, self._next_serial())

    def _write_after(self, delay_seconds: float) -> None:
        if self._call is not None:
            self._call.cancel()
        self._call = self._scheduler.call_later(delay_seconds, self.save_soon)

    def _next_serial(self) -> int:
        self._taken_serial += 1
        return self._taken_serial

    def _write_unless_stale(self, snapshot: SnapshotT, serial: int) -> None:
        with self._write_lock:
            if serial < self._written_serial:
                return
            self._write(snapshot)
            self._written_serial = serial

    def _cancel_scheduled(self) -> None:
        if self._call is not None:
            self._call.cancel()
            self._call = None
        self._latest_time = None

    def _on_written(self, _: None) -> None:
        self._is_running = False
        if self._is_requested:
            self._is_requested = False
            self.save_soon()

    def _on_write_failed(self, error: Exception) -> None:
        self._is_running = False
        self._is_requested = False
        if self._call is None:
            self._write_after(self.MAXIMUM_WAIT_SECONDS)
        self._on_failed(error)
