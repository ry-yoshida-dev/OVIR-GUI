import statistics
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from ....data_types import FloatArray


@dataclass(frozen=True)
class SizeDistribution:
    """
    Sizes of the kept findings of one class by pixel area, with the bounds of the COCO evaluation.

    Attributes
    ----------
    small_count : int
        Findings below 32².
    medium_count : int
        Findings from 32² to below 96².
    large_count : int
        Findings of 96² or more.
    median_area_share : float | None
        Median share of its picture a finding covers, in ``[0, 1]``; ``None`` without findings.
    """

    SMALL_AREA_LIMIT: ClassVar[float] = 32.0**2
    MEDIUM_AREA_LIMIT: ClassVar[float] = 96.0**2

    small_count: int
    medium_count: int
    large_count: int
    median_area_share: float | None

    @classmethod
    def of(cls, areas: FloatArray, area_shares: FloatArray) -> "SizeDistribution":
        """
        Count findings per band.

        Parameters
        ----------
        areas : FloatArray
            Pixel areas of the findings, shape (N,).
        area_shares : FloatArray
            Share of its picture each finding covers, shape (N,).

        Returns
        -------
        SizeDistribution
            Counts per band and the median share.
        """
        small_count: int = int(np.count_nonzero(areas < cls.SMALL_AREA_LIMIT))
        large_count: int = int(np.count_nonzero(areas >= cls.MEDIUM_AREA_LIMIT))
        return cls(
            small_count=small_count,
            medium_count=areas.size - small_count - large_count,
            large_count=large_count,
            median_area_share=statistics.median(np.sort(area_shares).tolist()) if area_shares.size > 0 else None,
        )
