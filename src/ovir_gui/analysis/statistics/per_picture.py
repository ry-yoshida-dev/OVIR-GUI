from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from ...data_types import Float64Array, Int64Array
from ...media import FrameKey
from ..finding_table import FindingTable


@dataclass(frozen=True)
class PictureStatistics:
    """
    Findings of one recognized picture.

    Attributes
    ----------
    frame_key : FrameKey
        Picture.
    finding_count : int
        Every stored finding.
    kept_count : int
        Findings kept in the review.
    kept_class_names : tuple[str, ...]
        Classes of the kept findings, most findings first.
    best_confidence : float | None
        Highest confidence of an accepted finding, kept or not; ``None`` without one.
    top_margin : float | None
        Score of the top class minus the score of the runner-up of a classification; ``None`` otherwise.
    """

    frame_key: FrameKey
    finding_count: int
    kept_count: int
    kept_class_names: tuple[str, ...]
    best_confidence: float | None
    top_margin: float | None

    @classmethod
    def of_pictures(
        cls, findings: FindingTable, top_margins: Sequence[float | None]
    ) -> tuple["PictureStatistics", ...]:
        """
        Gather the statistics of every picture.

        Parameters
        ----------
        findings : FindingTable
            Every listed finding of the pictures.
        top_margins : Sequence[float | None]
            ``top_margin`` of every picture.

        Returns
        -------
        tuple[PictureStatistics, ...]
            One entry per picture of ``findings``.
        """
        accepted: FindingTable = findings.selected(findings.is_accepted)
        best_confidences: Float64Array = np.full(len(findings.frame_keys), -np.inf, dtype=np.float64)
        np.maximum.at(best_confidences, accepted.picture_indices, accepted.confidences)
        kept: FindingTable = findings.selected(findings.is_kept)
        return tuple(
            cls(
                frame_key=frame_key,
                finding_count=finding_count,
                kept_count=kept_count,
                kept_class_names=kept_class_names,
                best_confidence=best_confidence if np.isfinite(best_confidence) else None,
                top_margin=top_margin,
            )
            for (
                frame_key,
                finding_count,
                kept_count,
                kept_class_names,
                best_confidence,
                top_margin,
            ) in zip(
                findings.frame_keys,
                findings.count_by_picture().tolist(),
                kept.count_by_picture().tolist(),
                cls._class_names_by_picture(kept),
                best_confidences.tolist(),
                top_margins,
                strict=True,
            )
        )

    @staticmethod
    def _class_names_by_picture(kept: FindingTable) -> list[tuple[str, ...]]:
        class_count: int = max(1, len(kept.class_names))
        pairs, first_rows, counts = np.unique(
            kept.picture_indices * class_count + kept.class_indices, return_index=True, return_counts=True
        )
        pictures: Int64Array = pairs // class_count
        order: Int64Array = np.lexsort((first_rows, -counts, pictures))
        names: list[str] = [kept.class_names[index] for index in (pairs % class_count)[order].tolist()]
        bounds: list[int] = np.searchsorted(pictures, np.arange(len(kept.frame_keys) + 1)).tolist()
        return [tuple(names[start:end]) for start, end in pairwise(bounds)]
