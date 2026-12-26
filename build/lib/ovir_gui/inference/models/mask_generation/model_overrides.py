from dataclasses import dataclass, replace
from typing import Self

from ...presets.override_limits import OverrideLimits
from ...presets.selection import ModelSelection
from ..model_overrides import ModelOverrides


@dataclass(frozen=True)
class MaskGenerationOverrides(ModelOverrides):
    """
    Values of a mask generator preset changed in the model settings.

    Attributes
    ----------
    predicted_iou_threshold : float | None
        Minimum predicted IoU of a kept mask in ``[0, 1]``, saved as the confidence threshold; ``None`` keeps the
        preset's.
    nms_iou_threshold : float | None
        IoU threshold of the box non-maximum suppression in ``[0, 1]``; ``None`` keeps overlapping masks.

    Raises
    ------
    ValueError
        If a threshold is outside ``[0, 1]``.
    """

    predicted_iou_threshold: float | None = None
    nms_iou_threshold: float | None = None

    def __post_init__(self) -> None:
        OverrideLimits.check_threshold("predicted_iou_threshold", self.predicted_iou_threshold)
        OverrideLimits.check_threshold("nms_iou_threshold", self.nms_iou_threshold)

    @classmethod
    def of_selection(cls, selection: ModelSelection) -> Self:
        """Take the minimum predicted IoU from the confidence threshold, and the NMS threshold."""
        return cls(
            predicted_iou_threshold=selection.confidence_threshold,
            nms_iou_threshold=selection.nms_iou_threshold,
        )

    def written_into(self, selection: ModelSelection) -> ModelSelection:
        """Write the minimum predicted IoU as the confidence threshold, and the NMS threshold."""
        return replace(
            selection,
            confidence_threshold=self.predicted_iou_threshold,
            nms_iou_threshold=self.nms_iou_threshold,
        )
