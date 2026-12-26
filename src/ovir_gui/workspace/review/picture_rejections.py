from dataclasses import dataclass, replace

from ...result_library import StoredResult


@dataclass(frozen=True)
class PictureRejections:
    """
    Rejected findings of one picture before and after a change of acceptance.

    Attributes
    ----------
    reviewed : StoredResult
        Result the indices refer to.
    before : frozenset[int]
        Findings rejected before the change.
    after : frozenset[int]
        Findings rejected after the change.
    """

    reviewed: StoredResult
    before: frozenset[int]
    after: frozenset[int]

    def reversed(self) -> "PictureRejections":
        """
        Make the change of this picture that takes this one back.

        Returns
        -------
        PictureRejections
            Same result with the rejections before and after swapped.
        """
        return PictureRejections(self.reviewed, self.after, self.before)

    def applied_to(self, stored: StoredResult) -> StoredResult:
        """
        Copy the current result of the picture with the rejections after the change.

        Parameters
        ----------
        stored : StoredResult
            Result now, which may come from recognizing or scoring the picture again since the change.

        Returns
        -------
        StoredResult
            The same findings rejected, as far as the result still holds them.
        """
        if stored.result is self.reviewed.result:
            return replace(stored, rejected_indices=self.after)
        return replace(stored, rejected_indices=frozenset()).with_rejections_of(
            replace(self.reviewed, rejected_indices=self.after)
        )
