from collections.abc import Sequence
from dataclasses import dataclass

from ..results import Finding, FrameResult, LabelMode, PixelBox
from .class_thresholds import ClassThresholds
from .duplicate_suppression import DuplicateSuppression


@dataclass(frozen=True)
class ReviewFilter:
    """
    Which stored findings pass the review.

    Among the findings the label mode lists, those reaching the minimum of their phrase pass, without the duplicates
    the suppression removes.

    Rejected findings suppress like kept ones, so rejecting a box never brings back the boxes it hid. Results are
    stored before every step, so changing the label mode, the minimums or the suppression needs no new recognition.

    Attributes
    ----------
    thresholds : ClassThresholds
        Minimum confidences applied first.
    suppression : DuplicateSuppression
        Removal of overlapping boxes of one class among the findings reaching their minimum.
    label_mode : LabelMode | None
        How many classes a classified picture may keep; ``None`` until the user chooses, following the native mode of
        each result.
    """

    thresholds: ClassThresholds
    suppression: DuplicateSuppression
    label_mode: LabelMode | None = None

    def label_mode_of(self, result: FrameResult) -> LabelMode:
        """
        Label mode applied to one result.

        Parameters
        ----------
        result : FrameResult
            Stored result.

        Returns
        -------
        LabelMode
            Chosen mode, or the native mode of the result until one is chosen.
        """
        return result.native_label_mode if self.label_mode is None else self.label_mode

    def findings_of(self, result: FrameResult) -> tuple[Finding, ...]:
        """
        Return the findings of a result the review lists.

        Parameters
        ----------
        result : FrameResult
            Stored result.

        Returns
        -------
        tuple[Finding, ...]
            The best class or every class of a classification, or every instance.
        """
        return result.findings_of(self.label_mode_of(result))

    def passing_indices_of(self, result: FrameResult) -> frozenset[int]:
        """
        Return the listed findings of a result passing the review.

        Parameters
        ----------
        result : FrameResult
            Stored result.

        Returns
        -------
        frozenset[int]
            Indices of the listed findings reaching their minimum and not removed as duplicates.
        """
        return self.passing_indices(self.findings_of(result))

    def reaching_indices(self, findings: Sequence[Finding]) -> frozenset[int]:
        """
        Return the findings reaching the minimum of their phrase, before the suppression.

        Parameters
        ----------
        findings : Sequence[Finding]
            Findings of one result.

        Returns
        -------
        frozenset[int]
            Indices of the findings reaching their minimum.
        """
        return frozenset(
            finding.index
            for finding in findings
            if self.thresholds.is_reaching_minimum(finding.class_name, finding.matched_prompt, finding.confidence)
        )

    def passing_indices(self, findings: Sequence[Finding]) -> frozenset[int]:
        """
        Return the findings passing the review.

        Parameters
        ----------
        findings : Sequence[Finding]
            Findings of one result.

        Returns
        -------
        frozenset[int]
            Indices of the findings reaching their minimum and not removed as duplicates.
        """
        reaching: frozenset[int] = self.reaching_indices(findings)
        if not self.suppression.is_enabled:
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
            overlap: float = self.suppression.overlap_threshold_of(finding.class_name)
            box: PixelBox = finding.box
            is_duplicate: bool = any(
                class_name == finding.class_name and kept_box.intersection_over_union(box) > overlap
                for class_name, kept_box in kept
            )
            if not is_duplicate:
                kept.append((finding.class_name, box))
                passing.add(finding.index)
        return frozenset(passing)
