from dataclasses import dataclass

import numpy as np

from ...data_types import IntArray
from ..finding_table import FindingTable
from .confidence.summary import ConfidenceSummary
from .confidence.threshold_curve import ThresholdCurve
from .size.distribution import SizeDistribution


@dataclass(frozen=True)
class ClassStatistics:
    """
    Findings of one class over some pictures.

    Attributes
    ----------
    class_name : str
        Class.
    picture_count : int
        Pictures with at least one kept finding of the class.
    finding_count : int
        Every stored finding of the class.
    rejected_count : int
        Findings the user rejected.
    below_minimum_count : int
        Findings kept by the user but filtered out by the review: below the minimum or suppressed as duplicates.
    kept_count : int
        Findings neither rejected nor filtered out.
    peak_count : int
        Most kept findings of the class in one picture.
    confidences : ConfidenceSummary | None
        Spread of the confidences of every stored finding; ``None`` without findings.
    kept_confidences : ConfidenceSummary | None
        Spread of the confidences of the kept findings; ``None`` without kept findings.
    threshold_curve : ThresholdCurve
        What every minimum confidence would keep of the accepted findings.
    sizes : SizeDistribution | None
        Sizes of the kept findings; ``None`` for classifications, which have no area.
    """

    class_name: str
    picture_count: int
    finding_count: int
    rejected_count: int
    below_minimum_count: int
    kept_count: int
    peak_count: int
    confidences: ConfidenceSummary | None
    kept_confidences: ConfidenceSummary | None
    threshold_curve: ThresholdCurve
    sizes: SizeDistribution | None

    @classmethod
    def of(cls, class_name: str, findings: FindingTable, has_sizes: bool) -> "ClassStatistics":
        """
        Gather the statistics of one class.

        Parameters
        ----------
        class_name : str
            Class.
        findings : FindingTable
            Every listed finding of the class.
        has_sizes : bool
            Whether the findings have an area.

        Returns
        -------
        ClassStatistics
            Counts, confidences and sizes of the findings.
        """
        accepted: FindingTable = findings.selected(findings.is_accepted)
        kept: FindingTable = findings.selected(findings.is_kept)
        counts_by_picture: IntArray = np.unique(kept.picture_indices, return_counts=True)[1]
        return cls(
            class_name=class_name,
            picture_count=counts_by_picture.size,
            finding_count=findings.confidences.size,
            rejected_count=findings.confidences.size - accepted.confidences.size,
            below_minimum_count=accepted.confidences.size - kept.confidences.size,
            kept_count=kept.confidences.size,
            peak_count=int(counts_by_picture.max(initial=0)),
            confidences=ConfidenceSummary.of(findings.confidences),
            kept_confidences=ConfidenceSummary.of(kept.confidences),
            threshold_curve=ThresholdCurve.of(accepted.confidences, accepted.picture_indices),
            sizes=SizeDistribution.of(kept.areas, kept.area_shares) if has_sizes else None,
        )
