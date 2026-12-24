from dataclasses import dataclass

from ...inference import ModelProfile
from ...result_library import ResultCatalog
from ...results import RecognitionTask
from ...review import ReviewFilter
from ...workspace import ChangeBasis


@dataclass(frozen=True)
class VideoResultsBasis:
    """
    What the documents of all frames of a video depend on, besides the results of the shown profile.

    Attributes
    ----------
    task : RecognitionTask
        Current task.
    review_filter : ReviewFilter
        Minimums, acceptance and duplicate suppression deciding which findings pass.
    shown_catalog : ResultCatalog | None
        Results of the shown profile; another catalog counts its changes anew.
    compared_catalog : ResultCatalog | None
        Results of the compared profile.
    compared_revision : int
        Changes to the compared results of the video.
    compared_profile : ModelProfile | None
        Profile compared with the shown one.
    change_basis : ChangeBasis
        What decides whether the results are outdated.
    """

    task: RecognitionTask
    review_filter: ReviewFilter
    shown_catalog: ResultCatalog | None
    compared_catalog: ResultCatalog | None
    compared_revision: int
    compared_profile: ModelProfile | None
    change_basis: ChangeBasis
