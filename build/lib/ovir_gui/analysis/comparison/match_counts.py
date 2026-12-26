from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class MatchCounts:
    """
    Kept findings of the shown and the compared model, and how many of them both models agree on.

    Attributes
    ----------
    shown_count : int
        Kept findings of the shown model.
    compared_count : int
        Kept findings of the compared model.
    matched_count : int
        Findings both models agree on.
    """

    shown_count: int
    compared_count: int
    matched_count: int

    @property
    def shown_only_count(self) -> int:
        """
        Findings only the shown model has.

        Returns
        -------
        int
            Shown minus matched.
        """
        return self.shown_count - self.matched_count

    @property
    def compared_only_count(self) -> int:
        """
        Findings only the compared model has.

        Returns
        -------
        int
            Compared minus matched.
        """
        return self.compared_count - self.matched_count
