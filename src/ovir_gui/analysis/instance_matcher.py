from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from ..data_types import BoolArray, Float64Array
from ..results import InstanceMask, PixelBoxes, RecognizedInstance
from .overlapping_pairs import OverlappingPairs


@dataclass(frozen=True)
class InstanceMatcher:
    """
    Pairs of instances of one picture overlapping by at least a threshold.

    Masks are compared pixel by pixel when both instances have one, boxes otherwise. The boxes of every pair are
    compared at once, and only the masks that could reach the threshold are unpacked.

    Attributes
    ----------
    iou_threshold : float
        Smallest intersection over union of a pair, in ``(0, 1]``.

    Raises
    ------
    ValueError
        If ``iou_threshold`` is outside ``(0, 1]``.
    """

    DEFAULT_IOU_THRESHOLD: ClassVar[float] = 0.5

    iou_threshold: float = DEFAULT_IOU_THRESHOLD

    def __post_init__(self) -> None:
        if not 0.0 < self.iou_threshold <= 1.0:
            raise ValueError(f"iou_threshold must be in (0, 1]. got {self.iou_threshold}")

    def overlapping(
        self, first: Sequence[RecognizedInstance], second: Sequence[RecognizedInstance], is_compared: BoolArray
    ) -> OverlappingPairs:
        """
        Find every pair reaching the threshold.

        Parameters
        ----------
        first : Sequence[RecognizedInstance]
            Instances of one side.
        second : Sequence[RecognizedInstance]
            Instances of the other side.
        is_compared : BoolArray
            Whether each pair is of interest, shape (F, S).

        Returns
        -------
        OverlappingPairs
            Pairs of interest reaching the threshold, ordered by their first and then their second instance.
        """
        if not is_compared.any():
            return OverlappingPairs.none()
        overlaps: Float64Array = self._boxes_of(first).intersection_over_union(self._boxes_of(second))
        first_mask_areas: Float64Array = self._mask_areas_of(first)
        second_mask_areas: Float64Array = self._mask_areas_of(second)
        # A mask IoU is at most the smaller area over the larger one; without both masks the bound is NaN.
        mask_bounds: Float64Array = np.minimum(first_mask_areas[:, None], second_mask_areas) / np.maximum(
            first_mask_areas[:, None], second_mask_areas
        )
        is_masked: BoolArray = ~np.isnan(mask_bounds)
        is_mask_compared: BoolArray = is_compared & is_masked & (overlaps > 0.0) & (mask_bounds >= self.iou_threshold)
        overlaps[is_masked] = 0.0
        for first_index, second_index in np.argwhere(is_mask_compared).tolist():
            first_mask: InstanceMask | None = first[first_index].mask
            second_mask: InstanceMask | None = second[second_index].mask
            if first_mask is not None and second_mask is not None:
                overlaps[first_index, second_index] = first_mask.intersection_over_union(second_mask)
        first_indices, second_indices = np.nonzero(is_compared & (overlaps >= self.iou_threshold))
        return OverlappingPairs(first_indices, second_indices, overlaps[first_indices, second_indices])

    def matched(
        self, first: Sequence[RecognizedInstance], second: Sequence[RecognizedInstance], is_compared: BoolArray
    ) -> OverlappingPairs:
        """
        Pair instances one to one, greedily from the most overlapping pair.

        Parameters
        ----------
        first : Sequence[RecognizedInstance]
            Instances of one model.
        second : Sequence[RecognizedInstance]
            Instances of the other model.
        is_compared : BoolArray
            Whether each pair may be formed, shape (F, S).

        Returns
        -------
        OverlappingPairs
            Pairs sharing no instance, most overlapping first.
        """
        candidates: OverlappingPairs = self.overlapping(first, second, is_compared)
        used_first: set[int] = set()
        used_second: set[int] = set()
        formed: list[int] = []
        for position in np.argsort(-candidates.overlaps, kind="stable").tolist():
            first_index: int = int(candidates.first_indices[position])
            second_index: int = int(candidates.second_indices[position])
            if first_index not in used_first and second_index not in used_second:
                used_first.add(first_index)
                used_second.add(second_index)
                formed.append(position)
        return candidates.selected(formed)

    @staticmethod
    def _boxes_of(instances: Sequence[RecognizedInstance]) -> PixelBoxes:
        return PixelBoxes.from_boxes(instance.box for instance in instances)

    @staticmethod
    def _mask_areas_of(instances: Sequence[RecognizedInstance]) -> Float64Array:
        return np.array(
            [np.nan if instance.mask is None else instance.mask.area for instance in instances], dtype=np.float64
        )
