from dataclasses import dataclass, replace
from typing import Self

from ...presets.override_limits import OverrideLimits
from ...presets.selection import ModelSelection
from ..model_overrides import ModelOverrides


@dataclass(frozen=True)
class DetectionOverrides(ModelOverrides):
    """
    Values of a detector preset changed in the model settings.

    Attributes
    ----------
    nms_iou_threshold : float | None
        IoU threshold of class-wise non-maximum suppression in ``[0, 1]``; ``None`` disables it.
    batch_size : int | None
        Pictures per forward pass, a power of two; ``None`` keeps the preset's.

    Raises
    ------
    ValueError
        If a threshold is outside ``[0, 1]`` or the batch size is not a positive power of two.
    """

    nms_iou_threshold: float | None = None
    batch_size: int | None = None

    def __post_init__(self) -> None:
        OverrideLimits.check_threshold("nms_iou_threshold", self.nms_iou_threshold)
        OverrideLimits.check_batch_size(self.batch_size)

    @classmethod
    def of_selection(cls, selection: ModelSelection) -> Self:
        """Take the NMS threshold and batch size."""
        return cls(
            nms_iou_threshold=selection.nms_iou_threshold,
            batch_size=selection.batch_size,
        )

    def written_into(self, selection: ModelSelection) -> ModelSelection:
        """Write the NMS threshold and batch size."""
        return replace(
            selection,
            nms_iou_threshold=self.nms_iou_threshold,
            batch_size=self.batch_size,
        )

    def with_batch_size(self, batch_size: int | None) -> Self:
        """Change the batch size."""
        return replace(self, batch_size=batch_size)
