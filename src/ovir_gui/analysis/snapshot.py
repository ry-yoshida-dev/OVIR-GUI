from collections.abc import Mapping
from dataclasses import dataclass

from ..media import FrameKey
from ..result_library import StoredResult
from ..results import RecognitionTask
from ..review import ReviewFilter
from .comparison.profile import ProfileComparison
from .statistics.profile import ResultStatistics


@dataclass(frozen=True, eq=False)
class AnalysisSnapshot:
    """
    Stored results and review settings at one moment, analyzed on another thread while the results keep changing.

    Attributes
    ----------
    task : RecognitionTask
        Task of the results.
    shown : Mapping[FrameKey, StoredResult]
        Results of the shown profile over the open media, in display order.
    compared : Mapping[FrameKey, StoredResult] | None
        Results of the compared profile; ``None`` while none is compared.
    class_names : tuple[str, ...]
        Current classes.
    review_filter : ReviewFilter
        Label mode, minimums and duplicate suppression of the review.
    picture_count : int
        Pictures of the open media to recognize, the recognized ones of ``shown`` included.
    """

    task: RecognitionTask
    shown: Mapping[FrameKey, StoredResult]
    compared: Mapping[FrameKey, StoredResult] | None
    class_names: tuple[str, ...]
    review_filter: ReviewFilter
    picture_count: int

    def statistics(self) -> ResultStatistics:
        """
        Gather the statistics of the shown results.

        Returns
        -------
        ResultStatistics
            Per class, per picture and how classes relate.
        """
        return ResultStatistics.from_results(self.task, self.shown, self.class_names, self.review_filter)

    def comparison(self) -> ProfileComparison | None:
        """
        Compare the kept findings of the two profiles class by class.

        Returns
        -------
        ProfileComparison | None
            ``None`` while no profile is compared.
        """
        if self.compared is None:
            return None
        return ProfileComparison.between(self.task, self.shown, self.compared, self.class_names, self.review_filter)
