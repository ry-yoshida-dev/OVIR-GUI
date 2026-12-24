from dataclasses import dataclass


@dataclass(frozen=True)
class StatusMessage:
    """
    Numbered message about what the workspace did, shown in passing or, as a warning, until the user dismisses it.

    Attributes
    ----------
    text : str
        Message for the user.
    serial : int
        Number of the message, telling a repeated message from the previous one.
    is_warning : bool
        Whether it tells about a problem the user should not miss, such as files that could not be opened.
    """

    text: str
    serial: int
    is_warning: bool = False
