from pydantic import BaseModel

from .....inference import SegmentationTarget


class UsageBody(BaseModel):
    """
    How the chosen segmentation model is used.

    Attributes
    ----------
    target : SegmentationTarget
        What is segmented.
    is_tracking : bool | None
        Whether objects are followed through a video, ignored for a target the model cannot track; ``None`` keeps what
        was last chosen for a target that can be tracked.
    """

    target: SegmentationTarget
    is_tracking: bool | None
