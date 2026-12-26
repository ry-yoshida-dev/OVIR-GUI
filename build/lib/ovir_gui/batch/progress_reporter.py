import time
from collections.abc import Callable
from typing import ClassVar

from ..workspace import Notice, NoticeLevel, RunProgress, StatusNotifier, WorkspaceTopic


class ProgressReporter:
    """
    ``WorkspaceObserver`` printing what a batch run does to a terminal and keeping the errors it was told.

    Status and activity messages are printed when they change, and the progress of the running job at most every
    ``PROGRESS_INTERVAL_SECONDS`` and when it completes.
    """

    PROGRESS_INTERVAL_SECONDS: ClassVar[float] = 2.0

    def __init__(
        self, notifier: StatusNotifier, progress: Callable[[], RunProgress | None], print_line: Callable[[str], None]
    ) -> None:
        """
        Follow a workspace.

        Parameters
        ----------
        notifier : StatusNotifier
            Notifier of the workspace, holding its status and activity messages.
        progress : Callable[[], RunProgress | None]
            Progress of the running job.
        print_line : Callable[[str], None]
            Prints one line of the run, given without the line end.
        """
        self._notifier: StatusNotifier = notifier
        self._progress: Callable[[], RunProgress | None] = progress
        self._print_line: Callable[[str], None] = print_line
        self._status_serial: int = notifier.status_serial
        self._activity_message: str = notifier.activity_message
        self._printed_progress: RunProgress | None = None
        self._progress_time: float = 0.0
        self._errors: list[Notice] = []

    @property
    def errors(self) -> tuple[Notice, ...]:
        """
        Errors the workspace reported so far.

        Returns
        -------
        tuple[Notice, ...]
            Error notices in order.
        """
        return tuple(self._errors)

    def on_changed(self, topics: frozenset[WorkspaceTopic]) -> None:
        """
        Print the status, activity and progress messages that changed.

        Parameters
        ----------
        topics : frozenset[WorkspaceTopic]
            Changed parts.
        """
        if WorkspaceTopic.STATE not in topics:
            return
        if self._notifier.status_serial != self._status_serial:
            self._status_serial = self._notifier.status_serial
            if self._notifier.status_message:
                self._print_line(self._notifier.status_message)
        activity: str = self._notifier.activity_message
        if activity != self._activity_message:
            self._activity_message = activity
            if activity:
                self._print_line(activity)
        self._print_progress()

    def on_notice(self, notice: Notice) -> None:
        """
        Keep an error; its title was printed as status already.

        Parameters
        ----------
        notice : Notice
            Message for the user.
        """
        if notice.level is NoticeLevel.ERROR:
            self._errors.append(notice)

    def _print_progress(self) -> None:
        progress: RunProgress | None = self._progress()
        if progress is None or progress == self._printed_progress:
            return
        now: float = time.monotonic()
        is_complete: bool = progress.processed_count >= progress.total_count
        if not is_complete and now - self._progress_time < self.PROGRESS_INTERVAL_SECONDS:
            return
        self._printed_progress = progress
        self._progress_time = now
        self._print_line(f"{progress.title}: {progress.processed_count}/{progress.total_count} pictures")
