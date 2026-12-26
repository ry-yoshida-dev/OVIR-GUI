from enum import Enum, auto


class WorkerSignal(Enum):
    """Request other than a job sent to the worker."""

    WAKE = auto()
    """Wait again, with the idle time changed."""
