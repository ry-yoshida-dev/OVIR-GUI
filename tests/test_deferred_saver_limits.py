from collections.abc import Callable

import pytest
from manual_scheduled_call import ManualScheduledCall
from manual_task_scheduler import ManualTaskScheduler

from ovir_gui.workspace import DeferredSaver


class RecordingTaskScheduler(ManualTaskScheduler):
    """
    Manual scheduler remembering the delay of every delayed call.
    """

    def __init__(self) -> None:
        super().__init__()
        self.delays: list[float] = []

    def call_later(self, delay_seconds: float, callback: Callable[[], None]) -> ManualScheduledCall:
        self.delays.append(delay_seconds)
        return super().call_later(delay_seconds, callback)


class TestDeferredSaverLimits:
    """
    A run of changes postpones a write only up to the maximum wait, a failed write is tried again without another
    change, and nothing is written at quit when everything is saved.
    """

    def setup_method(self) -> None:
        self.scheduler: RecordingTaskScheduler = RecordingTaskScheduler()
        self.written: list[int] = []
        self.failures: list[str] = []
        self.is_failing: bool = False
        self.saver: DeferredSaver[int] = DeferredSaver(
            self.scheduler, 2.0, lambda: 1, self._write, lambda error: self.failures.append(str(error))
        )

    def _write(self, snapshot: int) -> None:
        if self.is_failing:
            raise OSError("disk full")
        self.written.append(snapshot)

    def test_changes_postpone_a_write_up_to_the_maximum_wait(self, monkeypatch: pytest.MonkeyPatch) -> None:
        now: list[float] = [100.0]
        monkeypatch.setattr("ovir_gui.workspace.scheduling.deferred_saver.time.monotonic", lambda: now[0])
        for elapsed in (0.0, 15.0, 29.0, 31.0):
            now[0] = 100.0 + elapsed
            self.saver.schedule()
        assert self.scheduler.delays == [2.0, 2.0, 1.0, 0.0]
        self.scheduler.run_delayed()
        self.saver.schedule()
        assert self.scheduler.delays[-1] == 2.0

    def test_failed_write_is_tried_again(self) -> None:
        self.is_failing = True
        self.saver.save_soon()
        self.scheduler.run_blocking_work()
        assert self.failures == ["disk full"]
        self.is_failing = False
        self.scheduler.run_delayed()
        self.scheduler.run_blocking_work()
        assert self.written == [1]

    def test_nothing_is_written_at_quit_when_everything_is_saved(self) -> None:
        self.saver.save_now()
        assert self.written == []
