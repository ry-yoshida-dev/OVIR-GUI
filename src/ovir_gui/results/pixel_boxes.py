from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from ..data_types import FloatArray
from .pixel_box import PixelBox


@dataclass(frozen=True, eq=False)
class PixelBoxes:
    """
    Several boxes in pixels as one array, compared with other boxes all at once.

    Attributes
    ----------
    xyxy : FloatArray
        ``(left, top, right, bottom)`` of every box, shape (N, 4).

    Raises
    ------
    ValueError
        If ``xyxy`` is not of shape (N, 4).
    """

    xyxy: FloatArray

    def __post_init__(self) -> None:
        if self.xyxy.ndim != 2 or self.xyxy.shape[1] != 4:
            raise ValueError(f"boxes must be of shape (N, 4). got {self.xyxy.shape}")

    @classmethod
    def of(cls, boxes: Iterable[PixelBox]) -> "PixelBoxes":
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

    def intersection_over_union(self, other: "PixelBoxes") -> FloatArray:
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
        FloatArray
            Intersection area divided by union area in ``[0, 1]`` of each pair, shape (N, M); ``0`` when both boxes
            are empty.
        """
        first: FloatArray = self.xyxy
        second: FloatArray = other.xyxy
        # Two-dimensional temporaries reused in place keep large comparisons fast.
        widths: FloatArray = np.minimum(first[:, 2, None], second[:, 2])
        widths -= np.maximum(first[:, 0, None], second[:, 0])
        np.maximum(widths, 0.0, out=widths)
        heights: FloatArray = np.minimum(first[:, 3, None], second[:, 3])
        heights -= np.maximum(first[:, 1, None], second[:, 1])
        np.maximum(heights, 0.0, out=heights)
        intersections: FloatArray = widths
        intersections *= heights
        first_areas: FloatArray = (first[:, 2] - first[:, 0]) * (first[:, 3] - first[:, 1])
        second_areas: FloatArray = (second[:, 2] - second[:, 0]) * (second[:, 3] - second[:, 1])
        unions: FloatArray = np.add(first_areas[:, None], second_areas, out=heights)
        unions -= intersections
        return np.divide(intersections, unions, out=np.zeros_like(intersections), where=unions > 0.0)
