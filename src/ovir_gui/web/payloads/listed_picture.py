from dataclasses import dataclass

from ...media import FrameKey
from ...prompting import PromptChange
from ...result_library import StoredResult


@dataclass(frozen=True)
class ListedPicture:
    """
    Recognized picture of the result table.

    Attributes
    ----------
    frame_key : FrameKey
        Image or video frame.
    stored : StoredResult
        Its result.
    seconds : float | None
        Time of the frame in its video; ``None`` for an image.
    change : PromptChange | None
        How the classes changed since the picture was recognized; ``None`` when the result is up to date.
    """

    frame_key: FrameKey
    stored: StoredResult
    seconds: float | None
    change: PromptChange | None
