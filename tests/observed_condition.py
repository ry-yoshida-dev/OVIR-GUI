import threading


class ObservedCondition(threading.Condition):
    """
    Condition counting how often one thread started waiting on it, so a test knows when that thread is parked.

    A thread counted as waiting cannot act until the condition is notified, so after each notification the test waits
    for the next count and then sees everything that notification caused.
    """

    def __init__(self, thread_name: str) -> None:
        """
        Observe one thread.

        Parameters
        ----------
        thread_name : str
            Name of the thread whose waits are counted.
        """
        super().__init__()
        self._thread_name: str = thread_name
        self._wait_count: int = 0
        self._observer: threading.Condition = threading.Condition()

    @property
    def wait_count(self) -> int:
        """
        Waits the observed thread started.

        Returns
        -------
        int
            Count since construction.
        """
        with self._observer:
            return self._wait_count

    def wait(self, timeout: float | None = None) -> bool:
        """
        Wait until notified, counting the wait when called by the observed thread.

        Parameters
        ----------
        timeout : float | None, optional
            Most seconds to wait; ``None`` waits until notified.

        Returns
        -------
        bool
            False when the timeout passed.
        """
        if threading.current_thread().name == self._thread_name:
            with self._observer:
                self._wait_count += 1
                self._observer.notify_all()
        return super().wait(timeout)

    def wait_until_parked(self, count: int, timeout: float = 10.0) -> None:
        """
        Wait until the observed thread started its ``count``-th wait.

        Parameters
        ----------
        count : int
            Waits to reach.
        timeout : float, optional
            Seconds before the test fails.
        """
        with self._observer:
            assert self._observer.wait_for(lambda: self._wait_count >= count, timeout), (
                f"the thread did not wait {count} times"
            )
