import time
from collections.abc import Callable
from dataclasses import dataclass, field
from queue import Empty, SimpleQueue

from manual_task_scheduler import ManualTaskScheduler


@dataclass
class QueuedTaskScheduler(ManualTaskScheduler):
    """
    Task scheduler run by hand for a workspace with its worker thread: what the worker dispatches waits for the test.

    Attributes
    ----------
    dispatched : SimpleQueue[Callable[[], None]]
        Callbacks dispatched by other threads, in order.
    """

    dispatched: SimpleQueue[Callable[[], None]] = field(default_factory=SimpleQueue[Callable[[], None]])

    def dispatch(self, callback: Callable[[], None]) -> None:
        """
        Keep a callback until ``run_until``.

        Parameters
        ----------
        callback : Callable[[], None]
            Work to run.
        """
        self.dispatched.put(callback)

    def run_until(self, is_reached: Callable[[], bool], timeout_seconds: float = 10.0) -> None:
        """
        Run blocking work and dispatched callbacks on the calling thread until a state is reached.

        Parameters
        ----------
        is_reached : Callable[[], bool]
            Whether to stop.
        timeout_seconds : float, optional
            Longest wait.

        Raises
        ------
        AssertionError
            If the state is not reached in time.
        """
        deadline: float = time.monotonic() + timeout_seconds
        while not is_reached():
            assert time.monotonic() < deadline, "the state was not reached"
            self.run_blocking_work()
            try:
                self.dispatched.get(timeout=0.01)()
            except Empty:
                continue
