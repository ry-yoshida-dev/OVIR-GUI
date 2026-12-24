import threading
import time
from collections.abc import Callable
from typing import ClassVar

from .cancelled import ExportCancelled
from .step import ExportStep


class ExportProgress:
    """
    Tells how far an export running off the owning thread is, and stops it once the user cancelled it.

    The writers call ``begin`` at every stage, ``advance`` after every picture or frame and ``check`` where nothing is
    counted; all raise ``ExportCancelled`` once ``cancel`` was called, so the export stops at the next picture. Steps
    are reported at most every ``REPORT_INTERVAL_SECONDS``, apart from the start of a stage and its last picture.
    """

    REPORT_INTERVAL_SECONDS: ClassVar[float] = 0.25

    def __init__(
        self, report: Callable[[ExportStep], None] | None = None, clock: Callable[[], float] = time.monotonic
    ) -> None:
        """
        Follow an export.

        Parameters
        ----------
        report : Callable[[ExportStep], None] | None
            Called on the writing thread with every reported step; ``None`` reports nothing.
        clock : Callable[[], float]
            Seconds of a monotonic clock, spacing the reports.
        """
        self._report: Callable[[ExportStep], None] | None = report
        self._clock: Callable[[], float] = clock
        self._cancelled: threading.Event = threading.Event()
        self._title: str = ""
        self._processed_count: int = 0
        self._total_count: int | None = None
        self._reported_at: float | None = None

    @property
    def is_cancelled(self) -> bool:
        """
        Whether the user cancelled the export.

        Returns
        -------
        bool
            True once ``cancel`` was called.
        """
        return self._cancelled.is_set()

    def cancel(self) -> None:
        """Ask the export to stop at the next picture; safe to call from any thread."""
        self._cancelled.set()

    def begin(self, title: str, total_count: int | None) -> None:
        """
        Start a stage of the export.

        Parameters
        ----------
        title : str
            Stage, e.g. ``Copying``.
        total_count : int | None
            Pictures or frames the stage goes through; ``None`` when it is not counted.

        Raises
        ------
        ExportCancelled
            If the export was cancelled.
        """
        self.check()
        self._title = title
        self._processed_count = 0
        self._total_count = total_count
        self._send()

    def advance(self) -> None:
        """
        Count one more picture or frame of the stage as done.

        Raises
        ------
        ExportCancelled
            If the export was cancelled.
        """
        self.check()
        if self._total_count is None:
            return
        self._processed_count += 1
        is_last: bool = self._processed_count >= self._total_count
        if is_last or self._reported_at is None or self._clock() - self._reported_at >= self.REPORT_INTERVAL_SECONDS:
            self._send()

    def check(self) -> None:
        """
        Stop the export if it was cancelled.

        Raises
        ------
        ExportCancelled
            If the export was cancelled.
        """
        if self._cancelled.is_set():
            raise ExportCancelled

    def _send(self) -> None:
        self._reported_at = self._clock()
        if self._report is None:
            return
        is_counted: bool = self._total_count is not None
        self._report(
            ExportStep(
                title=self._title,
                processed_count=self._processed_count if is_counted else None,
                total_count=self._total_count,
            )
        )
