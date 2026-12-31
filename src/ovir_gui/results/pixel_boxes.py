from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from ..data_types import Float64Array
from .pixel_box import PixelBox


@dataclass(frozen=True, eq=False)
class PixelBoxes:
    """
    Several boxes in pixels as one array, compared with other boxes all at once.

    Attributes
    ----------
    xyxy : Float64Array
        ``(left, top, right, bottom)`` of every box, shape (N, 4).

    Raises
    ------
    ValueError
        If ``xyxy`` is not of shape (N, 4).
    """

    xyxy: Float64Array

    def __post_init__(self) -> None:
        if self.xyxy.ndim != 2 or self.xyxy.shape[1] != 4:
            raise ValueError(f"boxes must be of shape (N, 4). got {self.xyxy.shape}")

    @classmethod
    def from_boxes(cls, boxes: Iterable[PixelBox]) -> "PixelBoxes":
        """
        Gather boxes into one array.

        Parameters
        ----------
        boxes : Iterable[PixelBox]
            Boxes in order.

        Returns
        -------
        PixelBoxes
            The boxes in the same order.
        """
        return cls(np.array([box.xyxy for box in boxes], dtype=np.float64).reshape(-1, 4))

    def __len__(self) -> int:
        return int(self.xyxy.shape[0])

    def intersection_over_union(self, other: "PixelBoxes") -> Float64Array:
        """
        Overlap of every pair of these boxes and the other boxes.

        Each value equals ``PixelBox.intersection_over_union`` of the pair exactly, as it is computed by the same
        operations in the same precision.

        Parameters
        ----------
        other : PixelBoxes
            Boxes to compare with.

        Returns
        -------
        Float64Array
            Intersection area divided by union area in ``[0, 1]`` of each pair, shape (N, M); ``0`` when both boxes
            are empty.
        """
        first: Float64Array = self.xyxy
        second: Float64Array = other.xyxy
        # Two-dimensional temporaries reused in place keep large comparisons fast.
        widths: Float64Array = np.minimum(first[:, 2, None], second[:, 2])
        widths -= np.maximum(first[:, 0, None], second[:, 0])
        np.maximum(widths, 0.0, out=widths)
        heights: Float64Array = np.minimum(first[:, 3, None], second[:, 3])
        heights -= np.maximum(first[:, 1, None], second[:, 1])
        np.maximum(heights, 0.0, out=heights)
        intersections: Float64Array = widths
        intersections *= heights
        first_areas: Float64Array = (first[:, 2] - first[:, 0]) * (first[:, 3] - first[:, 1])
        second_areas: Float64Array = (second[:, 2] - second[:, 0]) * (second[:, 3] - second[:, 1])
        unions: Float64Array = np.add(first_areas[:, None], second_areas, out=heights)
        unions -= intersections
        return np.divide(intersections, unions, out=np.zeros_like(intersections), where=unions > 0.0)
