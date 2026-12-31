from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ...data_types import Float64Array, Int64Array
from ...result_library import StoredResult
from ...results import ClassScore
from ..class_matrix import ClassMatrix


@dataclass(frozen=True)
class ClassRanking:
    """
    Two best classes of every classified picture.

    Attributes
    ----------
    margins : tuple[float | None, ...]
        Top score minus runner-up score of every picture, in ``[0, 1]``; ``None`` with fewer than two classes.
    runner_ups : ClassMatrix
        Pictures per top class (row) and second-best class (column).
    """

    margins: tuple[float | None, ...]
    runner_ups: ClassMatrix

    @classmethod
    def from_results(cls, class_names: Sequence[str], results: Sequence[StoredResult]) -> "ClassRanking":
        """
        Rank the class scores of some pictures.

        Parameters
        ----------
        class_names : Sequence[str]
            Classes of the matrix; a ranked class missing here is left out of it.
        results : Sequence[StoredResult]
            Stored result of every picture; those holding instances have no margin.

        Returns
        -------
        ClassRanking
            Margins in the order of ``results`` with the counts per pair of classes.
        """
        positions: dict[str, int] = {name: index for index, name in enumerate(class_names)}
        margins: list[float | None] = []
        top_classes: list[int] = []
        second_classes: list[int] = []
        for stored in results:
            class_scores: tuple[ClassScore, ...] = stored.result.class_scores
            if len(class_scores) < 2:
                margins.append(None)
                continue
            scores: Float64Array = np.array([score.score for score in class_scores], dtype=np.float64)
            ranked: Int64Array = np.argsort(-scores, kind="stable")
            top: ClassScore = class_scores[int(ranked[0])]
            second: ClassScore = class_scores[int(ranked[1])]
            margins.append(max(0.0, min(1.0, top.score - second.score)))
            if top.class_name in positions and second.class_name in positions:
                top_classes.append(positions[top.class_name])
                second_classes.append(positions[second.class_name])
        return cls(
            margins=tuple(margins),
            runner_ups=ClassMatrix.from_pairs(
                class_names, np.array(top_classes, dtype=np.int64), np.array(second_classes, dtype=np.int64)
            ),
        )
