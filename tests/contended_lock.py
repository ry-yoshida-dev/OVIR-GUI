import threading
from types import TracebackType


class ContendedLock:
    """
    Lock telling when a thread starts waiting for it while it is held, so a test knows that thread is blocked.
    """

    def __init__(self) -> None:
        """
        Start unlocked and uncontended.
        """
        self._lock: threading.Lock = threading.Lock()
        self.contended: threading.Event = threading.Event()

    def __enter__(self) -> bool:
        return self.acquire()

    def __exit__(
        self, error_type: type[BaseException] | None, error: BaseException | None, traceback: TracebackType | None
    ) -> None:
        self.release()

    def acquire(self, is_blocking: bool = True, timeout: float = -1.0) -> bool:
        """
        Take the lock, first telling ``contended`` when another thread holds it.

        Parameters
        ----------
        is_blocking : bool, optional
            Whether to wait for the lock.
        timeout : float, optional
            Most seconds to wait; negative waits as long as needed.

        Returns
        -------
        bool
            Whether the lock was taken.
        """
        if self._lock.locked():
            self.contended.set()
        return self._lock.acquire(is_blocking, timeout)

    def release(self) -> None:
        """
        Release the lock.
        """
        self._lock.release()
