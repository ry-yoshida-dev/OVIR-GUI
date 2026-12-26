from dataclasses import dataclass

from ...media import FrameKey
from .failed_picture import FailedPicture


@dataclass(frozen=True)
class JobSummary:
    """
    How a job ended.

    Attributes
    ----------
    recognized_count : int
        Pictures recognized.
    unreadable_keys : tuple[FrameKey, ...]
        Pictures that could not be read.
    failed_pictures : tuple[FailedPicture, ...]
        Pictures the model failed on.
    is_cancelled : bool
        Whether the user cancelled the job before its end.
    """

    recognized_count: int
    unreadable_keys: tuple[FrameKey, ...]
    failed_pictures: tuple[FailedPicture, ...]
    is_cancelled: bool
