from dataclasses import dataclass

import numpy as np

from ..data_types import Float64Array, Int64Array


@dataclass(frozen=True, eq=False)
class OverlappingPairs:
    """
    Pairs of instances with their overlap.

    Attributes
    ----------
    first_indices : Int64Array
        Position of the first instance of every pair, shape (N,).
    second_indices : Int64Array
        Position of the second instance of every pair, shape (N,).
    overlaps : Float64Array
        Intersection over union of every pair, shape (N,).
    """

    first_indices: Int64Array
    second_indices: Int64Array
    overlaps: Float64Array

    @classmethod
    def none(cls) -> "OverlappingPairs":
        """
        Build an empty set of pairs.

        Returns
        -------
        OverlappingPairs
            No pair.
        """
        return cls(np.empty(0, dtype=np.int64), np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float64))

    def selected(self, positions: list[int]) -> "OverlappingPairs":
        """
        Build the set of some of the pairs.

        Parameters
        ----------
        positions : list[int]
            Positions of the pairs in the wanted order.

        Returns
        -------
        OverlappingPairs
            These pairs.
        """
        rows: Int64Array = np.array(positions, dtype=np.int64)
        return OverlappingPairs(self.first_indices[rows], self.second_indices[rows], self.overlaps[rows])
