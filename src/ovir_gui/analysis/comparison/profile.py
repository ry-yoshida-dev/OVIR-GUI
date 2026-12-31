from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from ...data_types import Int64Array
from ...media import FrameKey
from ...result_library import StoredResult
from ...results import RecognitionTask
from ...review import ReviewFilter
from ..class_matrix import ClassMatrix
from ..finding_table import FindingTable
from ..instance_matcher import InstanceMatcher
from .finding_matches import FindingMatches
from .per_class import ClassComparison
from .per_picture import PictureDisagreement


@dataclass(frozen=True)
class ProfileComparison:
    """
    Class-by-class comparison of the kept findings of two profiles of one task on the pictures both recognized.

    Instances are paired one to one by overlap within each class; classifications agree on each class both models
    keep for the picture, which in single-label mode means keeping the same best class.

    Attributes
    ----------
    picture_count : int
        Pictures both profiles recognized.
    iou_threshold : float
        Smallest overlap of a pair of instances.
    classes : tuple[ClassComparison, ...]
        Comparison of the current classes, then of classes only results report.
    pictures : tuple[PictureDisagreement, ...]
        Counts of every picture both profiles recognized, in the order considered.
    confusion : ClassMatrix | None
        Pictures per kept class of the shown (row) and the compared (column) model, a multi-label picture counting
        every pair of its kept classes; ``None`` unless classifying.
    """

    picture_count: int
    iou_threshold: float
    classes: tuple[ClassComparison, ...]
    pictures: tuple[PictureDisagreement, ...]
    confusion: ClassMatrix | None

    @classmethod
    def between(
        cls,
        task: RecognitionTask,
        shown: Mapping[FrameKey, StoredResult],
        compared: Mapping[FrameKey, StoredResult],
        class_names: Sequence[str],
        review_filter: ReviewFilter,
    ) -> "ProfileComparison":
        """
        Compare two profiles.

        Parameters
        ----------
        task : RecognitionTask
            Task of both profiles; classification compares labels, the others instances.
        shown : Mapping[FrameKey, StoredResult]
            Results of the shown profile.
        compared : Mapping[FrameKey, StoredResult]
            Results of the compared profile; pictures only one profile recognized are left out.
        class_names : Sequence[str]
            Current classes, listed first.
        review_filter : ReviewFilter
            Review deciding which findings of either profile are kept.

        Returns
        -------
        ProfileComparison
            Counts per class and per picture.
        """
        shown_results: dict[FrameKey, StoredResult] = {key: shown[key] for key in shown if key in compared}
        compared_results: dict[FrameKey, StoredResult] = {key: compared[key] for key in shown_results}
        names: dict[str, None] = dict.fromkeys(class_names)
        for key, stored in shown_results.items():
            for result in (stored.result, compared_results[key].result):
                names.update(dict.fromkeys(result.class_names))
        shown_kept: FindingTable = cls._kept_findings_of(shown_results, tuple(names), review_filter)
        compared_kept: FindingTable = cls._kept_findings_of(compared_results, tuple(names), review_filter)
        is_classification: bool = task is RecognitionTask.CLASSIFICATION
        matcher: InstanceMatcher = InstanceMatcher()
        matches: FindingMatches = (
            FindingMatches.of_labels(shown_kept, compared_kept)
            if is_classification
            else FindingMatches.of_instances(
                matcher, shown_kept, compared_kept, tuple(shown_results.values()), tuple(compared_results.values())
            )
        )
        return cls(
            picture_count=len(shown_results),
            iou_threshold=matcher.iou_threshold,
            classes=cls._classes_of(shown_kept, compared_kept, matches),
            pictures=cls._pictures_of(shown_kept, compared_kept, matches),
            confusion=ClassMatrix.from_shared_pictures(shown_kept, compared_kept) if is_classification else None,
        )

    def most_disagreeing_pictures(self, limit: int) -> tuple[PictureDisagreement, ...]:
        """
        Pictures where the two models differ most.

        Parameters
        ----------
        limit : int
            Most pictures returned.

        Returns
        -------
        tuple[PictureDisagreement, ...]
            Pictures with unmatched findings, most unmatched first.
        """
        ranked: list[PictureDisagreement] = sorted(
            (picture for picture in self.pictures if picture.unmatched_count > 0),
            key=lambda picture: -picture.unmatched_count,
        )
        return tuple(ranked[:limit])

    @property
    def disagreeing_picture_count(self) -> int:
        """
        Pictures with at least one unmatched finding.

        Returns
        -------
        int
            Count of such pictures.
        """
        return sum(1 for picture in self.pictures if picture.unmatched_count > 0)

    @staticmethod
    def _kept_findings_of(
        results: Mapping[FrameKey, StoredResult], class_names: Sequence[str], review_filter: ReviewFilter
    ) -> FindingTable:
        findings: FindingTable = FindingTable.from_results(results, class_names, review_filter)
        return findings.selected(findings.is_kept)

    @staticmethod
    def _classes_of(
        shown: FindingTable, compared: FindingTable, matches: FindingMatches
    ) -> tuple[ClassComparison, ...]:
        overlaps_by_class: defaultdict[int, list[float]] = defaultdict(list)
        if matches.overlaps is not None:
            for class_index, overlap in zip(matches.class_indices.tolist(), matches.overlaps.tolist(), strict=True):
                overlaps_by_class[class_index].append(overlap)
        class_count: int = len(shown.class_names)
        return tuple(
            ClassComparison(
                class_name=name,
                shown_count=shown_count,
                compared_count=compared_count,
                matched_count=matched_count,
                mean_matched_overlap=sum(overlaps) / len(overlaps)
                if (overlaps := overlaps_by_class.get(class_index))
                else None,
            )
            for class_index, (name, shown_count, compared_count, matched_count) in enumerate(
                zip(
                    shown.class_names,
                    np.bincount(shown.class_indices, minlength=class_count).tolist(),
                    np.bincount(compared.class_indices, minlength=class_count).tolist(),
                    np.bincount(matches.class_indices, minlength=class_count).tolist(),
                    strict=True,
                )
            )
        )

    @staticmethod
    def _pictures_of(
        shown: FindingTable, compared: FindingTable, matches: FindingMatches
    ) -> tuple[PictureDisagreement, ...]:
        matched_counts: Int64Array = np.bincount(matches.picture_indices, minlength=len(shown.frame_keys))
        return tuple(
            PictureDisagreement(
                frame_key=frame_key, shown_count=shown_count, compared_count=compared_count, matched_count=matched_count
            )
            for frame_key, shown_count, compared_count, matched_count in zip(
                shown.frame_keys,
                shown.count_by_picture().tolist(),
                compared.count_by_picture().tolist(),
                matched_counts.tolist(),
                strict=True,
            )
        )
