from pathlib import Path

import numpy as np
import pytest

from ovir_gui.analysis import (
    ClassMatrix,
    ConfidenceSummary,
    ProfileComparison,
    ResultStatistics,
    SizeDistribution,
    ThresholdCurve,
)
from ovir_gui.analysis.finding_table import FindingTable
from ovir_gui.analysis.statistics.class_ranking import ClassRanking
from ovir_gui.data_types import ImageSize
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptSignature
from ovir_gui.result_library import StoredResult
from ovir_gui.results import ClassScore, FrameResult, InstanceMask, PixelBox, RecognitionTask, RecognizedInstance
from ovir_gui.review import ClassThresholds, DuplicateSuppression, ReviewFilter

FIRST: FrameKey = FrameKey(Path("/media/first.png"))
SECOND: FrameKey = FrameKey(Path("/media/second.png"))
THIRD: FrameKey = FrameKey(Path("/media/third.png"))
SIZE: ImageSize = ImageSize(200, 100)


def instance_of(class_name: str, confidence: float, left: float, width: float = 40.0) -> RecognizedInstance:
    return RecognizedInstance(
        class_name=class_name,
        matched_prompt=class_name,
        confidence=confidence,
        box=PixelBox(left, 0.0, left + width, 40.0),
    )


def detection_of(*instances: RecognizedInstance) -> FrameResult:
    return FrameResult(task=RecognitionTask.DETECTION, image_size=SIZE, instances=instances)


def classification_of(*scores: tuple[str, float]) -> FrameResult:
    return FrameResult(
        task=RecognitionTask.CLASSIFICATION,
        image_size=SIZE,
        class_scores=tuple(
            ClassScore(
                class_name=name, score=score, logit=score, matched_prompt=name, similarity=None, matched_template=None
            )
            for name, score in scores
        ),
    )


def masked_instance_of(class_name: str, left: int, right: int) -> RecognizedInstance:
    """
    Instance whose box spans 0 to 40 but whose mask covers only the columns from ``left`` to ``right``.
    """
    dense = np.zeros((40, 40), dtype=np.bool_)
    dense[:, left:right] = True
    dense[0, :] = True
    mask: InstanceMask | None = InstanceMask.from_dense(dense)
    assert mask is not None
    return RecognizedInstance(class_name, class_name, 0.9, mask.box, mask)


def stored_of(results: dict[FrameKey, FrameResult]) -> dict[FrameKey, StoredResult]:
    return {
        frame_key: StoredResult(result=result, signature=PromptSignature(()), media_stamp=MediaStamp(0, 0))
        for frame_key, result in results.items()
    }


class TestThresholdCurve:
    """
    The curve counts what every minimum would keep, by findings and by pictures.
    """

    def test_counts_reach_each_step(self) -> None:
        curve: ThresholdCurve = ThresholdCurve.of(np.array([0.3, 0.8, 0.5]), np.array([0, 0, 3]))
        assert curve.finding_counts[0] == 3
        assert curve.finding_counts[30] == 3
        assert curve.finding_counts[31] == 2
        assert curve.finding_counts[50] == 2
        assert curve.finding_counts[51] == 1
        assert curve.finding_counts[100] == 0
        assert curve.picture_counts[50] == 2
        assert curve.picture_counts[51] == 1
        assert curve.picture_counts[81] == 0

    def test_full_confidence_reaches_the_last_step(self) -> None:
        assert ThresholdCurve.of(np.array([1.0]), np.array([0])).finding_counts[100] == 1


class TestConfidenceSummary:
    """
    Quantiles interpolate between the closest confidences.
    """

    def test_quantiles(self) -> None:
        summary: ConfidenceSummary | None = ConfidenceSummary.of(np.array([0.4, 0.0, 0.2, 0.1, 0.3]))
        assert summary is not None
        assert summary.median == pytest.approx(0.2)
        assert summary.lower_quartile == pytest.approx(0.1)
        assert summary.upper_decile == pytest.approx(0.36)
        assert summary.mean == pytest.approx(0.2)

    def test_no_confidences(self) -> None:
        assert ConfidenceSummary.of(np.empty(0)) is None


class TestSizeDistribution:
    """
    Sizes follow the COCO bounds.
    """

    def test_bounds(self) -> None:
        areas = np.array([32.0**2 - 1.0, 32.0**2, 96.0**2, 96.0**2 + 1.0])
        sizes: SizeDistribution = SizeDistribution.of(areas, np.array([0.1, 0.2, 0.4, 0.5]))
        assert (sizes.small_count, sizes.medium_count, sizes.large_count) == (1, 1, 2)
        assert sizes.median_area_share == pytest.approx(0.3)


class TestResultStatistics:
    """
    Classes, pictures and class relations of one profile, after the review.
    """

    def test_detection(self) -> None:
        results: dict[FrameKey, StoredResult] = stored_of(
            {
                FIRST: detection_of(
                    instance_of("car", 0.9, 0.0),
                    instance_of("bus", 0.7, 2.0),
                    instance_of("car", 0.62, 120.0),
                    instance_of("dog", 0.2, 60.0),
                ),
                SECOND: detection_of(instance_of("dog", 0.4, 0.0, width=10.0)),
                THIRD: detection_of(instance_of("car", 0.1, 0.0)),
            }
        )
        results[SECOND] = results[SECOND].with_accepted(frozenset({0}), False)
        statistics: ResultStatistics = ResultStatistics.of(
            RecognitionTask.DETECTION,
            results,
            ("car", "dog", "bus"),
            ReviewFilter(ClassThresholds(0.6), DuplicateSuppression()),
        )
        car, dog = statistics.classes[:2]
        assert (car.finding_count, car.kept_count, car.below_minimum_count, car.picture_count) == (3, 2, 1, 1)
        assert car.peak_count == 2
        assert (dog.rejected_count, dog.below_minimum_count, dog.kept_count) == (1, 1, 0)
        assert car.threshold_curve.picture_counts[10] == 2
        assert car.sizes is not None
        assert (car.sizes.small_count, car.sizes.medium_count) == (0, 2)
        assert car.sizes.median_area_share == pytest.approx(0.08)
        assert statistics.co_occurrence.counts[0] == (1, 0, 1)
        assert statistics.overlaps is not None
        assert statistics.overlaps.counts[0][2] == 1
        assert sum(map(sum, statistics.overlaps.counts)) == 2
        assert statistics.runner_ups is None
        assert statistics.empty_picture_count == 2
        assert statistics.kept_count_distribution(3) == (2, 0, 1)
        assert [picture.frame_key for picture in statistics.empty_pictures(5)] == [THIRD, SECOND]
        assert statistics.pictures[0].kept_class_names == ("car", "bus")
        assert statistics.pictures[0].borderline_count == 1
        assert [picture.frame_key for picture in statistics.borderline_pictures(5)] == [FIRST]

    def test_classification(self) -> None:
        results: dict[FrameKey, StoredResult] = stored_of(
            {
                FIRST: classification_of(("indoor", 0.55), ("outdoor", 0.45)),
                SECOND: classification_of(("indoor", 0.1), ("outdoor", 0.9)),
            }
        )
        statistics: ResultStatistics = ResultStatistics.of(
            RecognitionTask.CLASSIFICATION,
            results,
            ("indoor", "outdoor"),
            ReviewFilter(ClassThresholds(), DuplicateSuppression()),
        )
        assert statistics.overlaps is None
        assert statistics.runner_ups is not None
        assert statistics.runner_ups.counts == ((0, 1), (1, 0))
        assert statistics.margins is not None
        assert sum(statistics.margins.bin_counts) == 2
        assert statistics.classes[0].sizes is None
        assert [picture.frame_key for picture in statistics.ambiguous_pictures(1)] == [FIRST]


class TestProfileComparison:
    """
    Two profiles are compared on their kept findings only.
    """

    def test_detection_pairs_kept_instances(self) -> None:
        shown: dict[FrameKey, StoredResult] = stored_of(
            {FIRST: detection_of(instance_of("car", 0.9, 0.0), instance_of("car", 0.2, 100.0))}
        )
        compared: dict[FrameKey, StoredResult] = stored_of(
            {FIRST: detection_of(instance_of("car", 0.8, 4.0), instance_of("car", 0.7, 150.0))}
        )
        comparison: ProfileComparison = ProfileComparison.between(
            RecognitionTask.DETECTION,
            shown,
            compared,
            ("car",),
            ReviewFilter(ClassThresholds(0.5), DuplicateSuppression()),
        )
        car = comparison.classes[0]
        assert (car.shown_count, car.compared_count, car.matched_count) == (1, 2, 1)
        assert car.agreement == pytest.approx(0.5)
        assert car.mean_matched_overlap == pytest.approx(36.0 / 44.0)
        assert comparison.confusion is None
        assert comparison.most_disagreeing_pictures(5)[0].compared_only_count == 1

    def test_classification_confusion(self) -> None:
        shown: dict[FrameKey, StoredResult] = stored_of(
            {
                FIRST: classification_of(("indoor", 0.8), ("outdoor", 0.2)),
                SECOND: classification_of(("indoor", 0.3), ("outdoor", 0.7)),
            }
        )
        compared: dict[FrameKey, StoredResult] = stored_of(
            {
                FIRST: classification_of(("indoor", 0.4), ("outdoor", 0.6)),
                SECOND: classification_of(("indoor", 0.2), ("outdoor", 0.8)),
            }
        )
        comparison: ProfileComparison = ProfileComparison.between(
            RecognitionTask.CLASSIFICATION,
            shown,
            compared,
            ("indoor", "outdoor"),
            ReviewFilter(ClassThresholds(0.5), DuplicateSuppression()),
        )
        assert comparison.confusion is not None
        assert comparison.confusion.counts == ((0, 1), (0, 1))
        assert comparison.disagreeing_picture_count == 1

    def test_pictures_only_one_profile_recognized_are_left_out(self) -> None:
        shown: dict[FrameKey, StoredResult] = stored_of(
            {FIRST: detection_of(instance_of("car", 0.9, 0.0)), SECOND: detection_of(instance_of("car", 0.9, 0.0))}
        )
        compared: dict[FrameKey, StoredResult] = stored_of(
            {SECOND: detection_of(instance_of("car", 0.9, 0.0)), THIRD: detection_of(instance_of("car", 0.9, 0.0))}
        )
        comparison: ProfileComparison = ProfileComparison.between(
            RecognitionTask.DETECTION,
            shown,
            compared,
            ("car",),
            ReviewFilter(ClassThresholds(), DuplicateSuppression()),
        )
        assert comparison.picture_count == 1
        assert [picture.frame_key for picture in comparison.pictures] == [SECOND]
        car = comparison.classes[0]
        assert (car.shown_count, car.compared_count, car.matched_count) == (1, 1, 1)
        assert comparison.disagreeing_picture_count == 0
        assert comparison.iou_threshold == 0.5

    def test_classes_only_older_results_report_follow_the_current_ones(self) -> None:
        shown: dict[FrameKey, StoredResult] = stored_of(
            {FIRST: detection_of(instance_of("truck", 0.9, 0.0), instance_of("car", 0.9, 100.0))}
        )
        compared: dict[FrameKey, StoredResult] = stored_of({FIRST: detection_of(instance_of("lorry", 0.9, 0.0))})
        comparison: ProfileComparison = ProfileComparison.between(
            RecognitionTask.DETECTION,
            shown,
            compared,
            ("car", "bus"),
            ReviewFilter(ClassThresholds(), DuplicateSuppression()),
        )
        assert [entry.class_name for entry in comparison.classes] == ["car", "bus", "truck", "lorry"]
        assert [(entry.shown_only_count, entry.compared_only_count) for entry in comparison.classes] == [
            (1, 0),
            (0, 0),
            (1, 0),
            (0, 1),
        ]
        assert comparison.classes[1].agreement is None
        assert comparison.pictures[0].unmatched_count == 3

    def test_masks_are_compared_when_both_instances_have_one(self) -> None:
        shown: dict[FrameKey, StoredResult] = stored_of(
            {
                FIRST: detection_of(masked_instance_of("car", 0, 20)),
                SECOND: detection_of(masked_instance_of("car", 0, 40)),
                THIRD: detection_of(masked_instance_of("car", 0, 20)),
            }
        )
        compared: dict[FrameKey, StoredResult] = stored_of(
            {
                FIRST: detection_of(masked_instance_of("car", 20, 40)),
                SECOND: detection_of(masked_instance_of("car", 0, 36)),
                THIRD: detection_of(instance_of("car", 0.9, 0.0)),
            }
        )
        comparison: ProfileComparison = ProfileComparison.between(
            RecognitionTask.SEGMENTATION,
            shown,
            compared,
            ("car",),
            ReviewFilter(ClassThresholds(), DuplicateSuppression()),
        )
        assert [picture.matched_count for picture in comparison.pictures] == [0, 1, 1]
        car = comparison.classes[0]
        assert car.mean_matched_overlap == pytest.approx((1444 / 1600 + 1.0) / 2)


class TestClassMatrix:
    """
    Pictures shared by two classes are counted in chunks of pictures, the same as all at once.
    """

    def test_shared_pictures_past_one_chunk(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ClassMatrix, "PICTURE_CHUNK", 4)
        generator: np.random.Generator = np.random.default_rng(3)
        class_names: tuple[str, ...] = ("car", "dog", "bus")
        frame_keys: list[FrameKey] = [FrameKey(Path(f"/media/{index}.png")) for index in range(11)]

        def results_of() -> dict[FrameKey, StoredResult]:
            return stored_of(
                {
                    frame_key: detection_of(
                        *(
                            instance_of(str(generator.choice(class_names)), 0.9, float(position) * 50.0)
                            for position in range(int(generator.integers(0, 4)))
                        )
                    )
                    for frame_key in frame_keys
                }
            )

        review_filter: ReviewFilter = ReviewFilter(ClassThresholds(), DuplicateSuppression())
        rows: FindingTable = FindingTable.of(results_of(), class_names, review_filter)
        columns: FindingTable = FindingTable.of(results_of(), class_names, review_filter)
        expected: list[list[int]] = [[0] * 3 for _ in class_names]
        for picture in range(len(frame_keys)):
            row_classes: set[int] = set(rows.class_indices[rows.picture_indices == picture].tolist())
            column_classes: set[int] = set(columns.class_indices[columns.picture_indices == picture].tolist())
            for row in row_classes:
                for column in column_classes:
                    expected[row][column] += 1
        assert ClassMatrix.of_shared_pictures(rows, columns).counts == tuple(map(tuple, expected))
        assert ClassMatrix.of_shared_pictures(rows, rows).counts[0][0] == len(
            set(rows.picture_indices[rows.class_indices == 0].tolist())
        )


class TestClassRanking:
    """
    The two best classes of every classified picture give its margin and a runner-up pair.
    """

    def test_margins_and_runner_ups(self) -> None:
        results: list[StoredResult] = list(
            stored_of(
                {
                    FIRST: classification_of(("indoor", 0.2), ("outdoor", 0.7), ("night", 0.1)),
                    SECOND: classification_of(("indoor", 0.4), ("outdoor", 0.4)),
                    THIRD: classification_of(("indoor", 0.9)),
                }
            ).values()
        )
        results.append(stored_of({FIRST: detection_of(instance_of("car", 0.9, 0.0))})[FIRST])
        results.append(stored_of({FIRST: classification_of(("night", 0.8), ("indoor", 0.3))})[FIRST])
        ranking: ClassRanking = ClassRanking.of(("indoor", "outdoor"), results)
        assert ranking.margins[1:4] == (0.0, None, None)
        assert [ranking.margins[0], ranking.margins[4]] == pytest.approx([0.5, 0.5])
        assert ranking.runner_ups.class_names == ("indoor", "outdoor")
        assert ranking.runner_ups.counts == ((0, 1), (1, 0))
