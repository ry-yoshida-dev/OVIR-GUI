from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(order=True)
class DelayedCall:
    """
    Callback of ``CallingThreadScheduler`` waiting for its time, ordered by when it is due.

    Attributes
    ----------
    due_time : float
        Monotonic time from which the callback may run.
    sequence : int
        Scheduling order, running callbacks due at the same time in the order they were scheduled.
    callback : Callable[[], None]
        Work to run.
    is_cancelled : bool
        Whether the callback was cancelled before it ran.
    """

    due_time: float
    sequence: int
    callback: Callable[[], None] = field(compare=False)
    is_cancelled: bool = field(default=False, compare=False)

    def cancel(self) -> None:
        """Keep the callback from running; nothing happens if it already ran."""
        self.is_cancelled = True
