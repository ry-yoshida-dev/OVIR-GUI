from dataclasses import dataclass

from ...media import FrameKey
from .match_counts import MatchCounts


@dataclass(frozen=True)
class PictureDisagreement(MatchCounts):
    """
    Kept findings of the shown and the compared model on one picture both recognized.

    Attributes
    ----------
    frame_key : FrameKey
        Picture.
    """

    frame_key: FrameKey

    @property
    def unmatched_count(self) -> int:
        """
        Findings only one of the models has.

        Returns
        -------
        int
            Shown-only plus compared-only.
        """
        return self.shown_only_count + self.compared_only_count
