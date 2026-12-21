from dataclasses import dataclass

from .match_counts import MatchCounts


@dataclass(frozen=True)
class ClassComparison(MatchCounts):
    """
    Kept findings of one class by the shown and the compared model on the pictures both recognized.

    Matched findings are overlapping instances, or pictures both models classify as the class.

    Attributes
    ----------
    class_name : str
        Class.
    mean_matched_overlap : float | None
        Mean intersection over union of the matched instances; ``None`` for classifications or without matches.
    """

    class_name: str
    mean_matched_overlap: float | None

    @property
    def agreement(self) -> float | None:
        """
        Matched findings over the findings of either model, as the intersection over union of the two sets.

        Returns
        -------
        float | None
            Share in ``[0, 1]``; ``None`` when neither model has a finding.
        """
        union_count: int = self.shown_count + self.compared_count - self.matched_count
        return None if union_count == 0 else self.matched_count / union_count
