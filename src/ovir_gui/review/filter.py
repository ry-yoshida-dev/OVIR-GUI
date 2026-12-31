from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ..data_types import BoolArray
from ..results import Finding, FrameResult, LabelMode, PixelBox, PixelBoxes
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

    def finding_count_of(self, result: FrameResult) -> int:
        """
        Count the findings of a result the review lists.

        Parameters
        ----------
        result : FrameResult
            Stored result.

        Returns
        -------
        int
            Length of ``findings_of``.
        """
        return result.finding_count_of(self.label_mode_of(result))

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
        passing: set[int] = set()
        boxes_by_class: defaultdict[str, list[PixelBox]] = defaultdict(list)
        indices_by_class: defaultdict[str, list[int]] = defaultdict(list)
        for finding in candidates:
            if finding.box is None:
                passing.add(finding.index)
            else:
                boxes_by_class[finding.class_name].append(finding.box)
                indices_by_class[finding.class_name].append(finding.index)
        for class_name, boxes in boxes_by_class.items():
            passing.update(self._kept_indices(boxes, indices_by_class[class_name], class_name))
        return frozenset(passing)

    def _kept_indices(self, boxes: Sequence[PixelBox], indices: Sequence[int], class_name: str) -> list[int]:
        # Greedy suppression from the best box: a box goes when it overlaps a box kept before it.
        boxes_array: PixelBoxes = PixelBoxes.from_boxes(boxes)
        is_overlapping: BoolArray = boxes_array.intersection_over_union(
            boxes_array
        ) > self.suppression.overlap_threshold_of(class_name)
        is_suppressed: BoolArray = np.zeros(len(boxes), dtype=np.bool_)
        kept: list[int] = []
        for position, index in enumerate(indices):
            if not is_suppressed[position]:
                kept.append(index)
                is_suppressed |= is_overlapping[position]
        return kept
