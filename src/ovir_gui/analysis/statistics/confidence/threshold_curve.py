from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from ....data_types import Float64Array, Int64Array


@dataclass(frozen=True)
class ThresholdCurve:
    """
    Accepted findings of one class, and pictures with one, that each minimum confidence would keep.

    The minimums run from 0 to 1 in equal steps; duplicate suppression is not applied.

    Attributes
    ----------
    finding_counts : tuple[int, ...]
        Findings with a confidence at or above ``step / STEP_COUNT``, for every step.
    picture_counts : tuple[int, ...]
        Pictures whose best finding of the class reaches ``step / STEP_COUNT``, for every step.

    Raises
    ------
    ValueError
        If either count list does not have one count per step.
    """

    STEP_COUNT: ClassVar[int] = 100

    finding_counts: tuple[int, ...]
    picture_counts: tuple[int, ...]

    def __post_init__(self) -> None:
        expected: int = self.STEP_COUNT + 1
        if len(self.finding_counts) != expected or len(self.picture_counts) != expected:
            raise ValueError(f"a threshold curve needs {expected} counts per series")

    @classmethod
    def from_confidences(cls, confidences: Float64Array, picture_indices: Int64Array) -> "ThresholdCurve":
        """
        Count what every minimum keeps.

        Parameters
        ----------
        confidences : Float64Array
            Confidences of the accepted findings of the class, shape (N,).
        picture_indices : Int64Array
            Picture of every finding in ascending order, shape (N,).

        Returns
        -------
        ThresholdCurve
            Counts per step.
        """
        picture_starts: Int64Array = np.flatnonzero(np.diff(picture_indices, prepend=-1))
        best_confidences: Float64Array = (
            np.maximum.reduceat(confidences, picture_starts) if picture_starts.size > 0 else confidences
        )
        return cls(
            finding_counts=cls._counts_reaching_steps(confidences),
            picture_counts=cls._counts_reaching_steps(best_confidences),
        )

    @classmethod
    def _counts_reaching_steps(cls, confidences: Float64Array) -> tuple[int, ...]:
        reached_steps: Int64Array = np.clip((confidences * cls.STEP_COUNT + 1e-9).astype(np.int64), 0, cls.STEP_COUNT)
        counts: Int64Array = np.bincount(reached_steps, minlength=cls.STEP_COUNT + 1)
        return tuple(np.cumsum(counts[::-1])[::-1].tolist())
