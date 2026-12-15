from dataclasses import dataclass

import numpy as np

from ..data_types import FloatArray, IntArray


@dataclass(frozen=True, eq=False)
class OverlappingPairs:
    """
    Pairs of instances with their overlap.

    Attributes
    ----------
    first_indices : IntArray
        Position of the first instance of every pair, shape (N,).
    second_indices : IntArray
        Position of the second instance of every pair, shape (N,).
    overlaps : FloatArray
        Intersection over union of every pair, shape (N,).
    """

    first_indices: IntArray
    second_indices: IntArray
    overlaps: FloatArray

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
        rows: IntArray = np.array(positions, dtype=np.int64)
        return OverlappingPairs(self.first_indices[rows], self.second_indices[rows], self.overlaps[rows])
