import heapq
import itertools
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from queue import Empty, SimpleQueue
from typing import ClassVar

from ..workspace import ScheduledCall
from .delayed_call import DelayedCall


class CallingThreadScheduler:
    """
    ``TaskScheduler`` running the workspace on the thread that waits for it, for a run without a user interface.

    The thread calling ``run_until`` plays the role of the GUI thread: callbacks handed over by other threads and
    delayed callbacks run there while it waits, and blocking work runs on a thread pool. Nothing runs on the owning
    thread between waits, so the caller may use the workspace freely then.
    """

    LONGEST_IDLE_SECONDS: ClassVar[float] = 0.1

    def __init__(self) -> None:
        self._dispatched: SimpleQueue[Callable[[], None]] = SimpleQueue()
        self._delayed: list[DelayedCall] = []
        self._sequence: Iterator[int] = itertools.count()
        self._executor: ThreadPoolExecutor = ThreadPoolExecutor(thread_name_prefix="ovir-gui-run")

    def dispatch(self, callback: Callable[[], None]) -> None:
        """
        Run a callback on the owning thread at its next wait; safe to call from any thread.

        Parameters
        ----------
        callback : Callable[[], None]
            Work to run.
        """
        self._dispatched.put(callback)

    def call_later(self, delay_seconds: float, callback: Callable[[], None]) -> ScheduledCall:
        """
        Run a callback on the owning thread after a delay, at a wait of the owning thread.

        Parameters
        ----------
        delay_seconds : float
            Delay before the callback runs.
        callback : Callable[[], None]
            Work to run.

        Returns
        -------
        ScheduledCall
            Handle cancelling the callback.
        """
        delayed: DelayedCall = DelayedCall(time.monotonic() + delay_seconds, next(self._sequence), callback)
        heapq.heappush(self._delayed, delayed)
        return delayed

    def run_blocking[ResultT](
        self,
        task: Callable[[], ResultT],
        on_done: Callable[[ResultT], None],
        on_error: Callable[[Exception], None],
    ) -> None:
        """
        Run blocking work on the thread pool and report its outcome on the owning thread.

        Parameters
        ----------
        task : Callable[[], ResultT]
            Work to run on another thread.
        on_done : Callable[[ResultT], None]
            Called on the owning thread with the result of ``task``.
        on_error : Callable[[Exception], None]
            Called on the owning thread with the error ``task`` raised.
        """

        def report(finished: Future[ResultT]) -> None:
            error: BaseException | None = finished.exception()
            match error:
                case None:
                    on_done(finished.result())
                case Exception():
                    on_error(error)
                case _:
                    raise error

        future: Future[ResultT] = self._executor.submit(task)
        future.add_done_callback(lambda finished: self.dispatch(lambda: report(finished)))

    def run_until(self, is_reached: Callable[[], bool]) -> None:
        """
        Run the dispatched and due callbacks on the calling thread until a state is reached.

        Parameters
        ----------
        is_reached : Callable[[], bool]
            Whether to stop; checked before every callback.
        """
        while not is_reached():
            self._run_due()
            if is_reached():
                return
            try:
                callback: Callable[[], None] = self._dispatched.get(timeout=self._idle_seconds())
            except Empty:
                continue
            callback()

    def close(self) -> None:
        """Wait for the blocking work in flight and stop the thread pool; callbacks still waiting are dropped."""
        self._executor.shutdown(wait=True, cancel_futures=True)

    def _run_due(self) -> None:
        now: float = time.monotonic()
        while self._delayed and self._delayed[0].due_time <= now:
            delayed: DelayedCall = heapq.heappop(self._delayed)
            if not delayed.is_cancelled:
                delayed.callback()

    def _idle_seconds(self) -> float:
        if not self._delayed:
            return self.LONGEST_IDLE_SECONDS
        return min(self.LONGEST_IDLE_SECONDS, max(0.0, self._delayed[0].due_time - time.monotonic()))
