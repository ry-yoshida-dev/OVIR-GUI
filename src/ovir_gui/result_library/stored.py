from dataclasses import dataclass, replace
from typing import ClassVar

import numpy as np

from ..data_types import Float64Array
from ..media import MediaStamp
from ..prompting import PromptClass, PromptSignature
from ..results import FrameResult, PixelBoxes, RecognizedInstance
from ..review import ReviewFilter
from .class_renames import ClassRenames


@dataclass(frozen=True, eq=False)
class StoredResult:
    """
    Latest result of one picture with what it was recognized with and the findings the user rejected.

    Attributes
    ----------
    result : FrameResult
        What the model recognized.
    signature : PromptSignature
        What the classes queried, narrowed to the query kinds of the model.
    media_stamp : MediaStamp
        Stamp the media file had when the picture was read, telling later whether the result still applies to the file.
    rejected_indices : frozenset[int]
        Findings the user rejected; they stay stored but are left out of exports and statistics of kept findings.
    inference_seconds : float | None
        Time the model spent on the picture, its share of the mini-batch; ``None`` for results stored before it was
        recorded.
    """

    CARRIED_OVERLAP: ClassVar[float] = 0.5

    result: FrameResult
    signature: PromptSignature
    media_stamp: MediaStamp
    rejected_indices: frozenset[int] = frozenset()
    inference_seconds: float | None = None

    def is_accepted(self, index: int) -> bool:
        """
        Whether a finding is kept.

        Parameters
        ----------
        index : int
            Finding of the result.

        Returns
        -------
        bool
            False once the user rejected it.
        """
        return index not in self.rejected_indices

    def kept_indices(self, review_filter: ReviewFilter) -> frozenset[int]:
        """
        Find what the review keeps: listed in its label mode, accepted by the user and passing the review filter.

        Parameters
        ----------
        review_filter : ReviewFilter
            Label mode, minimums and duplicate suppression of the review.

        Returns
        -------
        frozenset[int]
            Indices of the kept findings.
        """
        return frozenset(index for index in review_filter.passing_indices_of(self.result) if self.is_accepted(index))

    def with_accepted(self, indices: frozenset[int], is_accepted: bool) -> "StoredResult":
        """
        Copy the result with some findings kept or rejected.

        Parameters
        ----------
        indices : frozenset[int]
            Findings to change, by the position of their class score or instance.
        is_accepted : bool
            True to keep them, False to reject them.

        Returns
        -------
        StoredResult
            Copy with the rejections updated.

        Raises
        ------
        IndexError
            If an index is outside the class scores or instances of the result.
        """
        finding_count: int = self.result.candidate_count
        if any(not 0 <= index < finding_count for index in indices):
            raise IndexError(f"finding indices must be in [0, {finding_count}). got {sorted(indices)}")
        rejected: frozenset[int] = self.rejected_indices - indices if is_accepted else self.rejected_indices | indices
        return replace(self, rejected_indices=rejected)

    def with_rejections_of(self, earlier: "StoredResult", renames: ClassRenames | None = None) -> "StoredResult":
        """
        Copy the result rejecting what the user rejected in an earlier result of the same picture.

        A class score is found again by its class. An instance is found again by a box overlapping by at least
        ``CARRIED_OVERLAP`` that is of the same class or matched the same prompt, as after renaming a class; each
        instance takes over the decision on at most one, the most overlapping first, so an accepted object beside a
        rejected one stays accepted. When only one instance is left of an accepted and a rejected one, it is accepted.

        Parameters
        ----------
        earlier : StoredResult
            Result replaced by this one.
        renames : ClassRenames | None, optional
            Classes renamed since the earlier result; ``None`` when none was.

        Returns
        -------
        StoredResult
            Copy with the rejections found again added; the result itself when there is none, or when the media file
            was replaced in between.
        """
        if not earlier.rejected_indices or earlier.media_stamp != self.media_stamp:
            return self
        known_renames: ClassRenames = renames or ClassRenames()
        carried: frozenset[int] = self._carried_scores(earlier, known_renames) | self._carried_instances(
            earlier, known_renames
        )
        return replace(self, rejected_indices=self.rejected_indices | carried) if carried else self

    def withheld_from(self, later: "StoredResult", renames: ClassRenames) -> "StoredResult | None":
        """
        Find the rejections a later result cannot take over, as it was recognized without their class.

        Parameters
        ----------
        later : StoredResult
            Result replacing this one.
        renames : ClassRenames
            Classes renamed since this result.

        Returns
        -------
        StoredResult | None
            This result rejecting only the findings whose class was queried then and is not now; ``None`` when there is
            none, or when the media file was replaced in between.
        """
        if not self.rejected_indices or self.media_stamp != later.media_stamp:
            return None
        withheld: frozenset[int] = frozenset(
            index
            for index in self.rejected_indices
            if self.signature.class_named(name := self.result.finding_of(index).class_name) is not None
            and later.signature.class_named(renames.name_in(later.signature, name)) is None
        )
        return replace(self, rejected_indices=withheld) if withheld else None

    def _carried_scores(self, earlier: "StoredResult", renames: ClassRenames) -> frozenset[int]:
        rejected_names: frozenset[str] = frozenset(
            renames.name_in(self.signature, score.class_name)
            for index, score in enumerate(earlier.result.class_scores)
            if index in earlier.rejected_indices
        )
        return frozenset(
            index for index, score in enumerate(self.result.class_scores) if score.class_name in rejected_names
        )

    def _carried_instances(self, earlier: "StoredResult", renames: ClassRenames) -> frozenset[int]:
        before: tuple[RecognizedInstance, ...] = earlier.result.instances
        now: tuple[RecognizedInstance, ...] = self.result.instances
        overlaps: Float64Array = PixelBoxes.from_boxes(instance.box for instance in before).intersection_over_union(
            PixelBoxes.from_boxes(instance.box for instance in now)
        )
        before_indices, now_indices = np.nonzero(overlaps >= self.CARRIED_OVERLAP)
        order: np.ndarray = np.argsort(-overlaps[before_indices, now_indices], kind="stable")
        unmatched_before: set[int] = set(range(len(before)))
        unmatched_now: set[int] = set(range(len(now)))
        carried: set[int] = set()
        overlapping: list[tuple[int, int]] = list(
            zip(before_indices[order].tolist(), now_indices[order].tolist(), strict=True)
        )
        pairs: list[tuple[int, int]] = [
            (before_index, now_index)
            for before_index, now_index in overlapping
            if self._is_same_query(before[before_index], now[now_index], renames)
        ]
        for before_index, now_index in pairs:
            if before_index not in unmatched_before or now_index not in unmatched_now:
                continue
            unmatched_before.remove(before_index)
            unmatched_now.remove(now_index)
            if before_index in earlier.rejected_indices:
                carried.add(now_index)
        # An accepted instance found nowhere else is the one a duplicate of it was rejected for.
        merged: set[int] = {
            now_index
            for before_index, now_index in pairs
            if before_index in unmatched_before and before_index not in earlier.rejected_indices
        }
        return frozenset(carried - merged)

    def _is_same_query(self, before: RecognizedInstance, now: RecognizedInstance, renames: ClassRenames) -> bool:
        if renames.name_in(self.signature, before.class_name) == now.class_name:
            return True
        # Every class drawn by exemplar boxes shares one label, which tells nothing about the class.
        return before.matched_prompt == now.matched_prompt and now.matched_prompt != PromptClass.EXEMPLAR_LABEL
