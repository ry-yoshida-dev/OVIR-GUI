from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ...data_types import Float64Array, Int64Array
from ...result_library import StoredResult
from ...results import RecognizedInstance
from ..finding_table import FindingTable
from ..instance_matcher import InstanceMatcher
from ..overlapping_pairs import OverlappingPairs


@dataclass(frozen=True, eq=False)
class FindingMatches:
    """
    Kept findings two models agree on.

    Attributes
    ----------
    picture_indices : Int64Array
        Picture of every match, shape (N,).
    class_indices : Int64Array
        Class of every match, shape (N,).
    overlaps : Float64Array | None
        Intersection over union of every matched pair of instances, shape (N,); ``None`` for classifications.
    """

    picture_indices: Int64Array
    class_indices: Int64Array
    overlaps: Float64Array | None

    @classmethod
    def of_labels(cls, shown: FindingTable, compared: FindingTable) -> "FindingMatches":
        """
        Match the classes both models keep for a picture.

        Parameters
        ----------
        shown : FindingTable
            Kept classes of the shown model.
        compared : FindingTable
            Kept classes of the compared model on the same pictures, with the same classes.

        Returns
        -------
        FindingMatches
            One match per picture and class kept by both.
        """
        class_count: int = max(1, len(shown.class_names))
        matched: Int64Array = np.intersect1d(
            shown.picture_indices * class_count + shown.class_indices,
            compared.picture_indices * class_count + compared.class_indices,
        )
        return cls(matched // class_count, matched % class_count, None)

    @classmethod
    def of_instances(
        cls,
        matcher: InstanceMatcher,
        shown: FindingTable,
        compared: FindingTable,
        shown_results: Sequence[StoredResult],
        compared_results: Sequence[StoredResult],
    ) -> "FindingMatches":
        """
        Pair the instances of each class one to one by overlap.

        Parameters
        ----------
        matcher : InstanceMatcher
            Matcher deciding how much a pair must overlap.
        shown : FindingTable
            Kept instances of the shown model.
        compared : FindingTable
            Kept instances of the compared model on the same pictures, with the same classes.
        shown_results : Sequence[StoredResult]
            Results holding the instances of ``shown``, one per picture.
        compared_results : Sequence[StoredResult]
            Results holding the instances of ``compared``, one per picture.

        Returns
        -------
        FindingMatches
            Matched pairs, the most overlapping ones of a picture first.
        """
        pair_counts: list[int] = []
        class_indices: list[Int64Array] = [np.empty(0, dtype=np.int64)]
        overlaps: list[Float64Array] = [np.empty(0, dtype=np.float64)]
        for shown_stored, compared_stored, shown_picture, compared_picture in zip(
            shown_results, compared_results, shown.by_picture(), compared.by_picture(), strict=True
        ):
            pairs: OverlappingPairs = matcher.matched(
                cls._instances_of(shown_stored, shown_picture),
                cls._instances_of(compared_stored, compared_picture),
                shown_picture.class_indices[:, None] == compared_picture.class_indices,
            )
            pair_counts.append(pairs.overlaps.size)
            class_indices.append(shown_picture.class_indices[pairs.first_indices])
            overlaps.append(pairs.overlaps)
        return cls(
            picture_indices=np.repeat(np.arange(len(pair_counts), dtype=np.int64), pair_counts),
            class_indices=np.concatenate(class_indices),
            overlaps=np.concatenate(overlaps),
        )

    @staticmethod
    def _instances_of(stored: StoredResult, findings: FindingTable) -> list[RecognizedInstance]:
        return [stored.result.instances[index] for index in findings.finding_indices.tolist()]
