from dataclasses import dataclass

from ...media import FrameKey
from ...results import FrameResult


@dataclass(frozen=True)
class DescribedPicture:
    """
    Recognized picture to describe in a result document.

    Attributes
    ----------
    frame_key : FrameKey
        Image or video frame.
    result : FrameResult
        What the model recognized on it.
    kept_indices : tuple[int, ...]
        Instances of the result kept in the review, in order.
    """

    frame_key: FrameKey
    result: FrameResult
    kept_indices: tuple[int, ...]
