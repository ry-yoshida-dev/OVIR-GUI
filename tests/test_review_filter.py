import random
from collections.abc import Sequence
from pathlib import Path

import pytest

from ovir_gui.results import Finding, PixelBox, RecognitionTask
from ovir_gui.review import ClassThresholds, DuplicateSuppression, ReviewFilter
from ovir_gui.storage import ClassThresholdStore, DuplicateSuppressionStore


def finding_of(index: int, class_name: str, matched_prompt: str, confidence: float, left: float) -> Finding:
    return Finding(
        index=index,
        class_name=class_name,
        matched_prompt=matched_prompt,
        confidence=confidence,
        box=PixelBox(left, 0.0, left + 10.0, 10.0),
        area=100.0,
        similarity=None,
        matched_template=None,
    )


def one_by_one_passing_indices(review_filter: ReviewFilter, findings: Sequence[Finding]) -> frozenset[int]:
    """
    Suppression as first written: every candidate is compared with each kept box in turn.
    """
    reaching: frozenset[int] = review_filter.reaching_indices(findings)
    if not review_filter.suppression.is_enabled:
        return reaching
    candidates: list[Finding] = sorted(
        (finding for finding in findings if finding.index in reaching),
        key=lambda finding: (-finding.confidence, finding.index),
    )
    kept: list[tuple[str, PixelBox]] = []
    passing: set[int] = set()
    for finding in candidates:
        if finding.box is None:
            passing.add(finding.index)
            continue
        overlap: float = review_filter.suppression.overlap_threshold_of(finding.class_name)
        box: PixelBox = finding.box
        if not any(
            class_name == finding.class_name and kept_box.intersection_over_union(box) > overlap
            for class_name, kept_box in kept
        ):
            kept.append((finding.class_name, box))
            passing.add(finding.index)
    return frozenset(passing)


def random_finding_of(rng: random.Random, index: int) -> Finding:
    left: float = float(rng.randrange(0, 60))
    top: float = float(rng.randrange(0, 60))
    width: float = float(rng.randrange(0, 30))
    height: float = float(rng.randrange(0, 30))
    return Finding(
        index=index,
        class_name=rng.choice(("car", "dog", "bus")),
        matched_prompt=rng.choice(("a", "b")),
        # Few distinct values, so that ties are broken by the index.
        confidence=rng.randrange(0, 5) / 4.0,
        box=None if rng.random() < 0.1 else PixelBox(left, top, left + width, top + height),
        area=width * height,
        similarity=None,
        matched_template=None,
    )


class TestReviewFilter:
    """
    Findings pass when they reach the minimum of their phrase and are not a lower-scored duplicate of their class.
    """

    def test_prompt_minimum_replaces_class_minimum(self) -> None:
        thresholds: ClassThresholds = ClassThresholds(0.2, {"car": 0.4}, {"car": {"suv": 0.8}})
        assert thresholds.minimum_of("car") == 0.4
        assert thresholds.minimum_of("car", "taxi") == 0.4
        assert thresholds.minimum_of("car", "suv") == 0.8
        assert thresholds.minimum_of("dog", "dog") == 0.2

    def test_findings_below_their_prompt_minimum_fail(self) -> None:
        review_filter: ReviewFilter = ReviewFilter(
            ClassThresholds(0.3, {}, {"car": {"suv": 0.7}}), DuplicateSuppression()
        )
        findings: list[Finding] = [
            finding_of(0, "car", "car", 0.5, 0.0),
            finding_of(1, "car", "suv", 0.5, 50.0),
            finding_of(2, "car", "car", 0.2, 100.0),
        ]
        assert review_filter.passing_indices(findings) == frozenset({0})

    def test_suppression_keeps_the_best_box_of_each_class(self) -> None:
        review_filter: ReviewFilter = ReviewFilter(ClassThresholds(), DuplicateSuppression(True, 0.5))
        findings: list[Finding] = [
            finding_of(0, "car", "car", 0.6, 1.0),
            finding_of(1, "car", "suv", 0.9, 0.0),
            finding_of(2, "dog", "dog", 0.5, 0.0),
            finding_of(3, "car", "car", 0.4, 40.0),
        ]
        assert review_filter.passing_indices(findings) == frozenset({1, 2, 3})

    def test_class_overlap_replaces_the_default_one(self) -> None:
        review_filter: ReviewFilter = ReviewFilter(ClassThresholds(), DuplicateSuppression(True, 0.5, {"car": 0.95}))
        findings: list[Finding] = [finding_of(0, "car", "car", 0.6, 1.0), finding_of(1, "car", "car", 0.9, 0.0)]
        assert review_filter.passing_indices(findings) == frozenset({0, 1})

    def test_disabled_suppression_keeps_duplicates(self) -> None:
        review_filter: ReviewFilter = ReviewFilter(ClassThresholds(), DuplicateSuppression(False, 0.1))
        findings: list[Finding] = [finding_of(0, "car", "car", 0.6, 1.0), finding_of(1, "car", "car", 0.9, 0.0)]
        assert review_filter.passing_indices(findings) == frozenset({0, 1})

    def test_findings_below_the_minimum_do_not_suppress(self) -> None:
        review_filter: ReviewFilter = ReviewFilter(ClassThresholds(0.5), DuplicateSuppression(True, 0.5))
        findings: list[Finding] = [finding_of(0, "car", "car", 0.6, 1.0), finding_of(1, "car", "car", 0.3, 0.0)]
        assert review_filter.passing_indices(findings) == frozenset({0})

    def test_renamed_class_drops_what_an_earlier_class_of_its_new_name_left(self) -> None:
        thresholds: ClassThresholds = ClassThresholds(0.1, {"dog": 0.8}, {"dog": {"puppy": 0.9}})
        renamed: ClassThresholds = thresholds.with_class_renamed("cat", "dog", {})
        assert renamed.minimum_of("dog") == 0.1
        assert renamed.minimum_of("dog", "puppy") == 0.1
        suppression: DuplicateSuppression = DuplicateSuppression(True, 0.5, {"dog": 0.9})
        assert suppression.with_class_renamed("cat", "dog").overlap_threshold_of("dog") == 0.5

    def test_renamed_class_keeps_its_own_minimums(self) -> None:
        thresholds: ClassThresholds = ClassThresholds(0.1, {"cat": 0.6, "dog": 0.8})
        assert thresholds.with_class_renamed("cat", "dog", {}).minimum_of("dog") == 0.6
        assert thresholds.with_class_renamed("cat", "cat", {}).minimum_of("cat") == 0.6

    def test_renamed_class_takes_its_prompt_minimums_along(self) -> None:
        thresholds: ClassThresholds = ClassThresholds(
            0.1, {"cat": 0.3}, {"cat": {"cat": 0.6, "kitten": 0.7}, "dog": {"puppy": 0.9}}
        )
        renamed: ClassThresholds = thresholds.with_class_renamed("cat", "feline", {"cat": "feline"})
        assert renamed == ClassThresholds(
            0.1, {"feline": 0.3}, {"feline": {"feline": 0.6, "kitten": 0.7}, "dog": {"puppy": 0.9}}
        )
        assert renamed.minimum_of("cat", "kitten") == 0.1
        assert thresholds.with_class_renamed("cat", "cat", {"cat": "feline"}) == thresholds

    def test_renamed_class_without_own_minimums_keeps_the_others(self) -> None:
        thresholds: ClassThresholds = ClassThresholds(0.1, {"dog": 0.8}, {"dog": {"puppy": 0.9}})
        assert thresholds.with_class_renamed("cat", "feline", {"cat": "feline"}) == thresholds
        suppression: DuplicateSuppression = DuplicateSuppression(True, 0.5, {"cat": 0.7, "dog": 0.9})
        assert suppression.with_class_renamed("cat", "feline") == DuplicateSuppression(
            True, 0.5, {"feline": 0.7, "dog": 0.9}
        )
        assert suppression.with_class_renamed("cat", "cat") == suppression
        assert suppression.with_class_renamed("bird", "parrot") == suppression

    def test_settings_compare_and_hash_by_value(self) -> None:
        thresholds: ClassThresholds = ClassThresholds(0.2, {"car": 0.4}, {"car": {"suv": 0.8}, "dog": {}})
        assert thresholds == ClassThresholds(0.2, {"car": 0.4}, {"car": {"suv": 0.8}})
        assert hash(thresholds) == hash(ClassThresholds(0.2, {"car": 0.4}, {"car": {"suv": 0.8}}))
        assert thresholds != ClassThresholds(0.2, {"car": 0.4}, {"car": {"suv": 0.7}})
        suppression: DuplicateSuppression = DuplicateSuppression(True, 0.4, {"car": 0.6})
        assert suppression == DuplicateSuppression(True, 0.4, {"car": 0.6})
        assert hash(suppression) == hash(DuplicateSuppression(True, 0.4, {"car": 0.6}))
        assert suppression != DuplicateSuppression(True, 0.4, {"car": 0.7})

    def test_settings_keep_a_copy_of_their_mappings(self) -> None:
        class_minimums: dict[str, float] = {"car": 0.4}
        thresholds: ClassThresholds = ClassThresholds(0.2, class_minimums)
        class_minimums["car"] = 0.9
        assert thresholds.minimum_of("car") == 0.4
        with pytest.raises(TypeError):
            thresholds.class_minimums["car"] = 0.9  # type: ignore[index]

    def test_invalid_settings_are_refused(self) -> None:
        with pytest.raises(ValueError, match="car/suv"):
            ClassThresholds(0.2, {}, {"car": {"suv": 1.5}})
        with pytest.raises(ValueError, match="blank"):
            ClassThresholds(0.2, {" ": 0.5})
        with pytest.raises(ValueError, match="overlap threshold of car"):
            DuplicateSuppression(True, 0.5, {"car": -0.1})

    def test_suppression_equals_the_one_by_one_comparison(self) -> None:
        rng: random.Random = random.Random(7)
        for _ in range(300):
            findings: list[Finding] = [random_finding_of(rng, index) for index in range(rng.randrange(0, 40))]
            review_filter: ReviewFilter = ReviewFilter(
                ClassThresholds(rng.choice((0.0, 0.25)), {"bus": 0.5}),
                DuplicateSuppression(True, rng.choice((0.0, 0.3, 0.5, 1.0)), {"dog": rng.choice((0.0, 0.2, 0.6, 1.0))}),
            )
            assert review_filter.passing_indices(findings) == one_by_one_passing_indices(review_filter, findings)

    def test_suppression_tells_classes_apart(self) -> None:
        review_filter: ReviewFilter = ReviewFilter(ClassThresholds(), DuplicateSuppression(True, 0.5))
        findings: list[Finding] = [
            finding_of(index, ("car", "dog")[index % 2], "p", 1.0 - index / 100.0, 0.0) for index in range(6)
        ]
        assert review_filter.passing_indices(findings) == frozenset({0, 1})


class TestReviewStores:
    """
    Phrase minimums and suppressions survive a restart per task.
    """

    def test_prompt_minimums_are_remembered(self, tmp_path: Path) -> None:
        store: ClassThresholdStore = ClassThresholdStore(tmp_path)
        thresholds: ClassThresholds = ClassThresholds(0.3, {"car": 0.4}, {"car": {"suv": 0.6}})
        saved: dict[RecognitionTask, ClassThresholds] = store.load()
        saved[RecognitionTask.DETECTION] = thresholds
        store.save(saved)
        assert store.load()[RecognitionTask.DETECTION] == thresholds

    def test_suppressions_are_remembered(self, tmp_path: Path) -> None:
        store: DuplicateSuppressionStore = DuplicateSuppressionStore(tmp_path)
        suppression: DuplicateSuppression = DuplicateSuppression(True, 0.45, {"car": 0.7})
        saved: dict[RecognitionTask, DuplicateSuppression] = store.load()
        saved[RecognitionTask.SEGMENTATION] = suppression
        store.save(saved)
        loaded: dict[RecognitionTask, DuplicateSuppression] = store.load()
        assert loaded[RecognitionTask.SEGMENTATION] == suppression
        assert loaded[RecognitionTask.DETECTION] == DuplicateSuppression()
