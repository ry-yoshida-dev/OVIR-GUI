from dataclasses import dataclass

import numpy as np
from segmentation_format import MaskPolygonizer, Polygon

from ...data_types import BoolArray


@dataclass(frozen=True)
class CroppedMaskPolygonizer(MaskPolygonizer):
    """
    ``MaskPolygonizer`` enlarging only the bounding box of the mask to trace it, with the same polygons as a result.

    Tracing works on the mask enlarged to twice its size, which for a whole picture takes four bytes per pixel however
    small the instance is.
    """

    def polygons(self, mask: BoolArray) -> tuple[Polygon, ...]:
        """
        Outer boundary of every connected region of a mask.

        Parameters
        ----------
        mask : BoolArray
            Binary mask, shape (H, W).

        Returns
        -------
        tuple[Polygon, ...]
            One polygon per region in pixels of the whole mask, largest area first; empty for an empty mask.
        """
        rows: np.ndarray = np.flatnonzero(mask.any(axis=1))
        columns: np.ndarray = np.flatnonzero(mask.any(axis=0))
        if rows.size == 0:
            return ()
        top: int = int(rows[0])
        left: int = int(columns[0])
        crop: BoolArray = mask[top : int(rows[-1]) + 1, left : int(columns[-1]) + 1]
        offset: np.ndarray = np.array((left, top), dtype=np.float64)
        return tuple(Polygon(points=polygon.points + offset) for polygon in super().polygons(crop))
