from dataclasses import dataclass

from ...media import FrameKey
from ...result_library import StoredResult


@dataclass(frozen=True)
class DescribedPicture:
    """
    Recognized picture to describe in a result document.

    Attributes
    ----------
    frame_key : FrameKey
        Image or video frame.
    stored : StoredResult
        What the model recognized on it, with the findings the user rejected.
    """

    frame_key: FrameKey
    stored: StoredResult
