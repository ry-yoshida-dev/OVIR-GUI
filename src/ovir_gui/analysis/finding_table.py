from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from ..data_types import BoolArray, Float64Array, Int64Array
from ..media import FrameKey
from ..result_library import StoredResult
from ..results import Finding
from ..review import ReviewFilter


@dataclass(frozen=True, eq=False)
class FindingTable:
    """
    Findings of some pictures in columns, one row per finding, so that they are counted with array operations.

    Rows follow the pictures and, within a picture, the order the review lists its findings in.

    Attributes
    ----------
    frame_keys : tuple[FrameKey, ...]
        Pictures, indexed by ``picture_indices``.
    class_names : tuple[str, ...]
        Classes, indexed by ``class_indices``: the known ones first, then those only the findings name, in order of
        appearance.
    picture_indices : Int64Array
        Picture of every finding in ascending order, shape (N,).
    class_indices : Int64Array
        Class of every finding, shape (N,).
    finding_indices : Int64Array
        Position of every finding in its result, shape (N,).
    confidences : Float64Array
        Confidence of every finding, shape (N,).
    is_accepted : BoolArray
        Whether the user did not reject the finding, shape (N,).
    is_kept : BoolArray
        Whether the finding is accepted and passes the review, shape (N,).
    """

    frame_keys: tuple[FrameKey, ...]
    class_names: tuple[str, ...]
    picture_indices: Int64Array
    class_indices: Int64Array
    finding_indices: Int64Array
    confidences: Float64Array
    is_accepted: BoolArray
    is_kept: BoolArray

    @classmethod
    def from_results(
        cls, results: Mapping[FrameKey, StoredResult], class_names: Sequence[str], review_filter: ReviewFilter
    ) -> "FindingTable":
        """
        Read the findings of some pictures.

        Parameters
        ----------
        results : Mapping[FrameKey, StoredResult]
            Stored result of every picture.
        class_names : Sequence[str]
            Classes listed first, even without findings.
        review_filter : ReviewFilter
            Label mode, minimums and duplicate suppression of the review.

        Returns
        -------
        FindingTable
            Every finding the review lists.
        """
        class_positions: dict[str, int] = {name: index for index, name in enumerate(dict.fromkeys(class_names))}
        finding_counts: list[int] = []
        class_indices: list[int] = []
        finding_indices: list[int] = []
        confidences: list[float] = []
        is_accepted: list[bool] = []
        is_passing: list[bool] = []
        for stored in results.values():
            findings: tuple[Finding, ...] = review_filter.findings_of(stored.result)
            passing: frozenset[int] = review_filter.passing_indices(findings)
            rejected: frozenset[int] = stored.rejected_indices
            finding_counts.append(len(findings))
            for finding in findings:
                class_name: str = finding.class_name
                class_indices.append(class_positions.setdefault(class_name, len(class_positions)))
                finding_indices.append(finding.index)
                confidences.append(finding.confidence)
                is_accepted.append(finding.index not in rejected)
                is_passing.append(finding.index in passing)
        picture_indices: Int64Array = np.repeat(np.arange(len(finding_counts), dtype=np.int64), finding_counts)
        accepted_column: BoolArray = np.array(is_accepted, dtype=np.bool_)
        return cls(
            frame_keys=tuple(results),
            class_names=tuple(class_positions),
            picture_indices=picture_indices,
            class_indices=np.array(class_indices, dtype=np.int64),
            finding_indices=np.array(finding_indices, dtype=np.int64),
            confidences=np.array(confidences, dtype=np.float64),
            is_accepted=accepted_column,
            is_kept=accepted_column & np.array(is_passing, dtype=np.bool_),
        )

    def selected(self, rows: Int64Array | BoolArray | slice) -> "FindingTable":
        """
        Build the table of some findings.

        Parameters
        ----------
        rows : Int64Array | BoolArray | slice
            Positions of the rows in ascending order, a mask over all of them, or a range.

        Returns
        -------
        FindingTable
            These rows with the same pictures and classes.
        """
        return FindingTable(
            frame_keys=self.frame_keys,
            class_names=self.class_names,
            picture_indices=self.picture_indices[rows],
            class_indices=self.class_indices[rows],
            finding_indices=self.finding_indices[rows],
            confidences=self.confidences[rows],
            is_accepted=self.is_accepted[rows],
            is_kept=self.is_kept[rows],
        )

    def by_class(self) -> tuple["FindingTable", ...]:
        """
        Split the findings by class.

        Returns
        -------
        tuple[FindingTable, ...]
            Findings of every class of ``class_names``, possibly none.
        """
        order: Int64Array = np.argsort(self.class_indices, kind="stable")
        ends: Int64Array = np.cumsum(np.bincount(self.class_indices, minlength=len(self.class_names)))
        return tuple(self.selected(rows) for rows in np.split(order, ends[:-1])) if self.class_names else ()

    def by_picture(self) -> tuple["FindingTable", ...]:
        """
        Split the findings by picture.

        Returns
        -------
        tuple[FindingTable, ...]
            Findings of every picture of ``frame_keys``, possibly none.
        """
        bounds: list[int] = np.searchsorted(self.picture_indices, np.arange(len(self.frame_keys) + 1)).tolist()
        return tuple(self.selected(slice(start, end)) for start, end in pairwise(bounds))

    def count_by_picture(self) -> Int64Array:
        """
        Count the findings of every picture.

        Returns
        -------
        Int64Array
            Count per picture of ``frame_keys``, shape (P,).
        """
        return np.bincount(self.picture_indices, minlength=len(self.frame_keys))
