from dataclasses import dataclass

from ...results import FrameResult


@dataclass(frozen=True)
class PictureRejections:
    """
    Rejected findings of one picture before and after a change of acceptance.

    Attributes
    ----------
    result : FrameResult
        Result the indices refer to; once the picture is recognized again, they no longer apply.
    before : frozenset[int]
        Findings rejected before the change.
    after : frozenset[int]
        Findings rejected after the change.
    """

    result: FrameResult
    before: frozenset[int]
    after: frozenset[int]

    def reversed(self) -> "PictureRejections":
        """
        Make the change of this picture that takes this one back.

        Returns
        -------
        PictureRejections
            Same result with the rejections before and after swapped.
        """
        return PictureRejections(self.result, self.after, self.before)
