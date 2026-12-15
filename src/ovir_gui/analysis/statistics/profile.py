from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from ...data_types import BoolArray, IntArray
from ...media import FrameKey
from ...result_library import StoredResult
from ...results import RecognitionTask, RecognizedInstance
from ...review import ReviewFilter
from ..class_matrix import ClassMatrix
from ..finding_table import FindingTable
from ..instance_matcher import InstanceMatcher
from ..overlapping_pairs import OverlappingPairs
from .class_ranking import ClassRanking
from .confidence.histogram import ConfidenceHistogram
from .per_class import ClassStatistics
from .per_picture import PictureStatistics


@dataclass(frozen=True)
class ResultStatistics:
    """
    Statistics of the findings of one profile over some pictures: per class, per picture, and how classes relate.

    Attributes
    ----------
    picture_count : int
        Recognized pictures considered.
    classes : tuple[ClassStatistics, ...]
        Statistics of the current classes in class order, followed by classes only older results report.
    pictures : tuple[PictureStatistics, ...]
        Statistics of every picture in the order considered.
    co_occurrence : ClassMatrix
        Pictures with kept findings of both classes; the diagonal counts pictures with the class at all.
    overlaps : ClassMatrix | None
        Pairs of kept findings of two different classes overlapping by at least ``OVERLAP_THRESHOLD`` on one picture,
        hinting at phrases that describe the same objects; ``None`` for classifications.
    runner_ups : ClassMatrix | None
        Pictures per top class (row) and second-best class (column) of a classification; ``None`` otherwise.
    margins : ConfidenceHistogram | None
        Top score minus runner-up score of every classified picture; ``None`` otherwise.
    """

    OVERLAP_THRESHOLD: ClassVar[float] = 0.5
    BORDERLINE_MARGIN: ClassVar[float] = 0.05

    picture_count: int
    classes: tuple[ClassStatistics, ...]
    pictures: tuple[PictureStatistics, ...]
    co_occurrence: ClassMatrix
    overlaps: ClassMatrix | None
    runner_ups: ClassMatrix | None
    margins: ConfidenceHistogram | None

    @classmethod
    def of(
        cls,
        task: RecognitionTask,
        results: Mapping[FrameKey, StoredResult],
        class_names: Sequence[str],
        review_filter: ReviewFilter,
    ) -> "ResultStatistics":
        """
        Gather the statistics of some pictures.

        Parameters
        ----------
        task : RecognitionTask
            Task of the profile.
        results : Mapping[FrameKey, StoredResult]
            Stored result of every picture to consider.
        class_names : Sequence[str]
            Current classes, listed first even without findings.
        review_filter : ReviewFilter
            Label mode, minimums and duplicate suppression of the review; accepted findings failing it count as below
            the minimum.

        Returns
        -------
        ResultStatistics
            Statistics of the pictures.
        """
        findings: FindingTable = FindingTable.of(results, class_names, review_filter)
        kept: FindingTable = findings.selected(findings.is_kept)
        is_classification: bool = task is RecognitionTask.CLASSIFICATION
        ranking: ClassRanking = ClassRanking.of(findings.class_names, tuple(results.values()))
        return cls(
            picture_count=len(results),
            classes=tuple(
                ClassStatistics.of(name, class_findings, has_sizes=not is_classification)
                for name, class_findings in zip(findings.class_names, findings.by_class(), strict=True)
            ),
            pictures=PictureStatistics.of_pictures(findings, ranking.margins, cls.BORDERLINE_MARGIN),
            co_occurrence=ClassMatrix.of_shared_pictures(kept, kept),
            overlaps=None if is_classification else cls._overlaps_of(kept, tuple(results.values())),
            runner_ups=ranking.runner_ups if is_classification else None,
            margins=ConfidenceHistogram.of(margin for margin in ranking.margins if margin is not None)
            if is_classification
            else None,
        )

    @property
    def kept_count(self) -> int:
        """
        Kept findings over every class.

        Returns
        -------
        int
            Sum of the kept counts.
        """
        return sum(entry.kept_count for entry in self.classes)

    @property
    def finding_count(self) -> int:
        """
        Stored findings over every class.

        Returns
        -------
        int
            Sum of the finding counts.
        """
        return sum(entry.finding_count for entry in self.classes)

    @property
    def rejected_count(self) -> int:
        """
        Rejected findings over every class.

        Returns
        -------
        int
            Sum of the rejected counts.
        """
        return sum(entry.rejected_count for entry in self.classes)

    @property
    def below_minimum_count(self) -> int:
        """
        Filtered-out findings over every class.

        Returns
        -------
        int
            Sum of the below-minimum counts.
        """
        return sum(entry.below_minimum_count for entry in self.classes)

    @property
    def empty_picture_count(self) -> int:
        """
        Recognized pictures without a kept finding.

        Returns
        -------
        int
            Count of pictures keeping nothing.
        """
        return sum(1 for picture in self.pictures if picture.kept_count == 0)

    def most_kept_pictures(self, limit: int) -> tuple[PictureStatistics, ...]:
        """
        Pictures keeping the most findings.

        Parameters
        ----------
        limit : int
            Most pictures returned.

        Returns
        -------
        tuple[PictureStatistics, ...]
            Pictures keeping anything, most kept findings first.
        """
        ranked: list[PictureStatistics] = sorted(
            (picture for picture in self.pictures if picture.kept_count > 0), key=lambda picture: -picture.kept_count
        )
        return tuple(ranked[:limit])

    def empty_pictures(self, limit: int) -> tuple[PictureStatistics, ...]:
        """
        Recognized pictures keeping nothing, those closest to keeping a finding first.

        Parameters
        ----------
        limit : int
            Most pictures returned.

        Returns
        -------
        tuple[PictureStatistics, ...]
            Pictures by descending best confidence, pictures without any accepted finding last.
        """
        ranked: list[PictureStatistics] = sorted(
            (picture for picture in self.pictures if picture.kept_count == 0),
            key=lambda picture: 1.0 if picture.best_confidence is None else -picture.best_confidence,
        )
        return tuple(ranked[:limit])

    def borderline_pictures(self, limit: int) -> tuple[PictureStatistics, ...]:
        """
        Pictures whose kept findings depend most on the exact minimums.

        Parameters
        ----------
        limit : int
            Most pictures returned.

        Returns
        -------
        tuple[PictureStatistics, ...]
            Pictures with borderline findings, most first.
        """
        ranked: list[PictureStatistics] = sorted(
            (picture for picture in self.pictures if picture.borderline_count > 0),
            key=lambda picture: -picture.borderline_count,
        )
        return tuple(ranked[:limit])

    @property
    def borderline_picture_count(self) -> int:
        """
        Pictures with at least one borderline finding.

        Returns
        -------
        int
            Count of such pictures.
        """
        return sum(1 for picture in self.pictures if picture.borderline_count > 0)

    def ambiguous_pictures(self, limit: int) -> tuple[PictureStatistics, ...]:
        """
        Classified pictures whose top two classes score closest.

        Parameters
        ----------
        limit : int
            Most pictures returned.

        Returns
        -------
        tuple[PictureStatistics, ...]
            Pictures by ascending top margin; empty unless classifying.
        """
        ranked: list[PictureStatistics] = sorted(
            (picture for picture in self.pictures if picture.top_margin is not None),
            key=lambda picture: picture.top_margin if picture.top_margin is not None else 1.0,
        )
        return tuple(ranked[:limit])

    def kept_count_distribution(self, bucket_count: int) -> tuple[int, ...]:
        """
        Pictures by how many findings they keep.

        Parameters
        ----------
        bucket_count : int
            Buckets; the last one gathers every picture keeping ``bucket_count - 1`` findings or more.

        Returns
        -------
        tuple[int, ...]
            Pictures keeping 0, 1, … findings.

        Raises
        ------
        ValueError
            If ``bucket_count`` is below 2.
        """
        if bucket_count < 2:
            raise ValueError(f"bucket_count must be at least 2. got {bucket_count}")
        buckets: list[int] = [0] * bucket_count
        for picture in self.pictures:
            buckets[min(picture.kept_count, bucket_count - 1)] += 1
        return tuple(buckets)

    @classmethod
    def _overlaps_of(cls, kept: FindingTable, results: Sequence[StoredResult]) -> ClassMatrix:
        matcher: InstanceMatcher = InstanceMatcher(cls.OVERLAP_THRESHOLD)
        first_classes: list[IntArray] = [np.empty(0, dtype=np.int64)]
        second_classes: list[IntArray] = [np.empty(0, dtype=np.int64)]
        for stored, picture in zip(results, kept.by_picture(), strict=True):
            classes: IntArray = picture.class_indices
            instances: list[RecognizedInstance] = [
                stored.result.instances[index] for index in picture.finding_indices.tolist()
            ]
            is_compared: BoolArray = np.triu(classes[:, None] != classes, k=1)
            pairs: OverlappingPairs = matcher.overlapping(instances, instances, is_compared)
            first_classes.append(classes[pairs.first_indices])
            second_classes.append(classes[pairs.second_indices])
        first: IntArray = np.concatenate(first_classes)
        second: IntArray = np.concatenate(second_classes)
        return ClassMatrix.of(kept.class_names, np.concatenate((first, second)), np.concatenate((second, first)))
