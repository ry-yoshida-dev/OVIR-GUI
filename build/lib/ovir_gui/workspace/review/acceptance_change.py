from collections.abc import Mapping
from dataclasses import dataclass

from ...media import FrameKey
from .picture_rejections import PictureRejections


@dataclass(frozen=True)
class AcceptanceChange:
    """
    Findings kept or rejected at once, as the rejections of each changed picture before and after.

    Undoing restores the earlier rejections of every picture, so findings rejected one by one before a bulk change
    stay rejected and the others become kept again.

    Attributes
    ----------
    description : str
        What the change did, such as ``rejecting 67 findings``.
    pictures : Mapping[FrameKey, PictureRejections]
        Rejections of each picture whose findings changed.
    """

    description: str
    pictures: Mapping[FrameKey, PictureRejections]

    def reversed(self) -> "AcceptanceChange":
        """
        Make the change that takes this one back.

        Returns
        -------
        AcceptanceChange
            Change restoring the rejections from before this one.
        """
        return AcceptanceChange(
            self.description, {frame_key: rejections.reversed() for frame_key, rejections in self.pictures.items()}
        )
