from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from ..data_types import Float64Array, Int64Array
from .finding_table import FindingTable


@dataclass(frozen=True)
class ClassMatrix:
    """
    Counts of every ordered pair of classes.

    It counts, for example, pictures two classes share, or findings one model gives one class and the other model
    another.

    Attributes
    ----------
    class_names : tuple[str, ...]
        Classes of the rows and of the columns, in the same order.
    counts : tuple[tuple[int, ...], ...]
        ``counts[row][column]`` for the classes at those positions.

    Raises
    ------
    ValueError
        If the counts are not square over the classes or a count is negative.
    """

    PICTURE_CHUNK: ClassVar[int] = 2048

    class_names: tuple[str, ...]
    counts: tuple[tuple[int, ...], ...]

    def __post_init__(self) -> None:
        size: int = len(self.class_names)
        if len(self.counts) != size or any(len(row) != size for row in self.counts):
            raise ValueError(f"counts must be {size} by {size}")
        if any(min(row) < 0 for row in self.counts):
            raise ValueError("counts must not be negative")

    @classmethod
    def from_pairs(cls, class_names: Sequence[str], rows: Int64Array, columns: Int64Array) -> "ClassMatrix":
        """
        Count pairs of classes.

        Parameters
        ----------
        class_names : Sequence[str]
            Classes of the rows and columns.
        rows : Int64Array
            Position of the row class of every pair, shape (N,).
        columns : Int64Array
            Position of the column class of every pair, shape (N,).

        Returns
        -------
        ClassMatrix
            Counts in class order.
        """
        size: int = len(class_names)
        return cls._of_counts(
            class_names, np.bincount(rows * size + columns, minlength=size * size).reshape(size, size)
        )

    @classmethod
    def from_shared_pictures(cls, rows: FindingTable, columns: FindingTable) -> "ClassMatrix":
        """
        Count the pictures holding a finding of the row class and one of the column class.

        Parameters
        ----------
        rows : FindingTable
            Findings of the row classes.
        columns : FindingTable
            Findings of the column classes on the same pictures, with the same classes.

        Returns
        -------
        ClassMatrix
            Counts in class order.
        """
        size: int = len(rows.class_names)
        counts: Int64Array = np.zeros((size, size), dtype=np.int64)
        for start in range(0, len(rows.frame_keys), cls.PICTURE_CHUNK):
            row_presence: Float64Array = cls._presence(rows, start)
            column_presence: Float64Array = row_presence if columns is rows else cls._presence(columns, start)
            counts += (row_presence.T @ column_presence).astype(np.int64)
        return cls._of_counts(rows.class_names, counts)

    @classmethod
    def _presence(cls, findings: FindingTable, start: int) -> Float64Array:
        first, last = np.searchsorted(findings.picture_indices, (start, start + cls.PICTURE_CHUNK)).tolist()
        presence: Float64Array = np.zeros((cls.PICTURE_CHUNK, len(findings.class_names)), dtype=np.float64)
        presence[findings.picture_indices[first:last] - start, findings.class_indices[first:last]] = 1.0
        return presence

    @classmethod
    def _of_counts(cls, class_names: Sequence[str], counts: Int64Array) -> "ClassMatrix":
        return cls(class_names=tuple(class_names), counts=tuple(map(tuple, counts.tolist())))
