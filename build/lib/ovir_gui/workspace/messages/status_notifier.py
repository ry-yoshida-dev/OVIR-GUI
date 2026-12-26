from collections.abc import Callable
from typing import ClassVar

from .notice import Notice
from .observer import WorkspaceObserver
from .status_message import StatusMessage
from .topic import WorkspaceTopic


class StatusNotifier:
    """
    Tells the views following the workspace what changed, and keeps the status and activity messages they show.

    Every status message is numbered, so a view can tell a repeated message from the previous one. The latest warning is
    kept beside the status until the user dismisses it, so later messages do not hide it.
    """

    INITIAL_STATUS: ClassVar[str] = "Open images or videos to start."

    def __init__(self) -> None:
        self._observers: list[WorkspaceObserver] = []
        self._status: StatusMessage = StatusMessage(self.INITIAL_STATUS, 0)
        self._warning: StatusMessage | None = None
        self._activity_message: str = ""

    @property
    def status(self) -> StatusMessage:
        """
        Latest status with its number.

        Returns
        -------
        StatusMessage
            Status, whether or not it is a warning.
        """
        return self._status

    @property
    def warning(self) -> StatusMessage | None:
        """
        Latest warning the user has not dismissed.

        Returns
        -------
        StatusMessage | None
            ``None`` while there is nothing to warn about.
        """
        return self._warning

    @property
    def status_message(self) -> str:
        """
        Latest status for the user.

        Returns
        -------
        str
            Message, possibly empty.
        """
        return self._status.text

    @property
    def status_serial(self) -> int:
        """
        Number of status messages posted so far.

        Returns
        -------
        int
            Counter telling a repeated message from the previous one.
        """
        return self._status.serial

    @property
    def activity_message(self) -> str:
        """
        What the worker is doing.

        Returns
        -------
        str
            E.g. the model being loaded; empty while idle.
        """
        return self._activity_message

    def add_observer(self, observer: WorkspaceObserver) -> None:
        """
        Follow the changes and notices of the workspace.

        Parameters
        ----------
        observer : WorkspaceObserver
            View to tell.
        """
        self._observers.append(observer)

    def remove_observer(self, observer: WorkspaceObserver) -> None:
        """
        Stop telling a view.

        Parameters
        ----------
        observer : WorkspaceObserver
            View added before; nothing happens otherwise.
        """
        if observer in self._observers:
            self._observers.remove(observer)

    def changed(self, *topics: WorkspaceTopic) -> None:
        """
        Tell every view which parts of the workspace changed.

        Parameters
        ----------
        *topics : WorkspaceTopic
            Changed parts.
        """
        changed_topics: frozenset[WorkspaceTopic] = frozenset(topics)
        for observer in tuple(self._observers):
            observer.on_changed(changed_topics)

    def inform(self, message: str, is_warning: bool = False) -> None:
        """
        Post a status message.

        Parameters
        ----------
        message : str
            Message for the user.
        is_warning : bool, optional
            Whether the message tells about a problem and stays until the user dismisses it.
        """
        self._status = StatusMessage(message, self._status.serial + 1, is_warning)
        if is_warning:
            self._warning = self._status
        self.changed(WorkspaceTopic.STATE)

    def dismiss_warning(self, serial: int) -> None:
        """
        Stop showing a warning the user has read.

        Parameters
        ----------
        serial : int
            Number of the warning; nothing happens when a newer one took its place.
        """
        if self._warning is None or self._warning.serial != serial:
            return
        self._warning = None
        self.changed(WorkspaceTopic.STATE)

    def alert(self, title: str, message: str) -> None:
        """
        Post an error as status and as a notice every view shows prominently.

        Parameters
        ----------
        title : str
            What failed.
        message : str
            Error message.
        """
        self.inform(f"{title}.")
        notice: Notice = Notice.error(title, message)
        for observer in tuple(self._observers):
            observer.on_notice(notice)

    def show_activity(self, message: str) -> None:
        """
        Show what the worker is doing.

        Parameters
        ----------
        message : str
            Progress message.
        """
        self._activity_message = message

    def clear_activity(self) -> None:
        """Show that the worker does nothing."""
        self._activity_message = ""

    def save_reporting_failure(self, save: Callable[[], None], failure_text: str) -> None:
        """
        Save something, posting a notice instead of raising when the file cannot be written.

        Parameters
        ----------
        save : Callable[[], None]
            Writes the file; may raise ``OSError``, or ``ValueError`` for a value the file cannot hold.
        failure_text : str
            Title of the notice posted on failure, whose message is the error.
        """
        try:
            save()
        except (OSError, ValueError) as error:
            self.alert(failure_text, str(error))
