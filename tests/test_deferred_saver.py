from threading import Event, Thread

import pytest
from contended_lock import ContendedLock
from manual_task_scheduler import ManualTaskScheduler

from ovir_gui.workspace import DeferredSaver
from ovir_gui.workspace.scheduling import deferred_saver as deferred_saver_module


class TestDeferredSaver:
    """
    Changes are written once after the quiet time, off the owning thread, a change during a write is written right
    after it, a failed write is reported, and a write at quit waits for a running write without being overwritten by
    an older one.
    """

    def setup_method(self) -> None:
        self.scheduler: ManualTaskScheduler = ManualTaskScheduler()
        self.state: int = 0
        self.written: list[int] = []
        self.failures: list[str] = []
        self.is_failing: bool = False
        self.saver: DeferredSaver[int] = DeferredSaver(
            self.scheduler, 2.0, lambda: self.state, self._write, lambda error: self.failures.append(str(error))
        )

    def _write(self, snapshot: int) -> None:
        if self.is_failing:
            raise OSError("disk full")
        self.written.append(snapshot)

    def test_changes_in_quick_succession_are_written_once(self) -> None:
        self.state = 1
        self.saver.schedule()
        self.state = 2
        self.saver.schedule()
        assert len(self.scheduler.delayed) == 1
        self.scheduler.run_delayed()
        assert self.written == []
        self.scheduler.run_blocking_work()
        assert self.written == [2]

    def test_change_during_a_write_is_written_after_it(self) -> None:
        self.state = 1
        self.saver.save_soon()
        self.state = 2
        self.saver.save_soon()
        assert len(self.scheduler.blocking) == 1
        self.scheduler.run_blocking_work()
        assert self.written == [1]
        self.scheduler.run_blocking_work()
        assert self.written == [1, 2]

    def test_save_now_writes_at_once_and_cancels_the_scheduled_write(self) -> None:
        self.state = 5
        self.saver.schedule()
        self.saver.save_now()
        assert self.written == [5]
        assert self.scheduler.delayed == []

    def test_failed_write_is_reported(self) -> None:
        self.is_failing = True
        self.saver.save_soon()
        self.scheduler.run_blocking_work()
        assert self.failures == ["disk full"]
        self.is_failing = False
        self.state = 3
        self.saver.save_soon()
        self.scheduler.run_blocking_work()
        assert self.written == [3]

    def test_save_now_waits_for_a_running_write(self, monkeypatch: pytest.MonkeyPatch) -> None:
        write_lock: ContendedLock = ContendedLock()
        monkeypatch.setattr(deferred_saver_module, "Lock", lambda: write_lock)
        started: Event = Event()
        release: Event = Event()
        log: list[str] = []

        def slow_write(snapshot: int) -> None:
            log.append(f"start:{snapshot}")
            if snapshot == 1:
                started.set()
                assert release.wait(10.0)
            log.append(f"end:{snapshot}")

        saver: DeferredSaver[int] = DeferredSaver(self.scheduler, 2.0, lambda: self.state, slow_write, print)
        self.state = 1
        saver.save_soon()
        background: Thread = Thread(target=self.scheduler.run_blocking_work)
        background.start()
        assert started.wait(10.0)
        self.state = 2
        quitting: Thread = Thread(target=saver.save_now)
        quitting.start()
        assert write_lock.contended.wait(10.0), "save_now did not wait for the running write"
        assert log == ["start:1"]
        release.set()
        background.join()
        quitting.join()
        assert log == ["start:1", "end:1", "start:2", "end:2"]

    def test_older_background_write_does_not_replace_a_save_now(self) -> None:
        self.state = 1
        self.saver.save_soon()
        self.state = 2
        self.saver.save_now()
        self.scheduler.run_blocking_work()
        assert self.written == [2]
