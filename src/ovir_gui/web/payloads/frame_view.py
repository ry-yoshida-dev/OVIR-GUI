from dataclasses import dataclass

from ...inference import ModelProfile
from ...media import FrameKey
from ...prompting import PromptChange
from ...result_library import StoredResult
from ...results import FrameResult, RecognitionTask
from ...review import ReviewFilter


@dataclass(frozen=True)
class FrameView:
    """
    What is shown over one picture, detached from the workspace so that its document can be built on any thread.

    Attributes
    ----------
    frame_key : FrameKey
        Shown image or video frame.
    displayed_key : FrameKey | None
        Recognized picture whose result is shown; ``None`` without one.
    stored : StoredResult | None
        Result of the shown profile.
    change : PromptChange | None
        How the classes changed since the result was recognized.
    compared_result : FrameResult | None
        Result of the compared profile.
    compared_profile : ModelProfile | None
        Profile compared with the shown one.
    task : RecognitionTask
        Current task.
    review_filter : ReviewFilter
        Minimums, acceptance and duplicate suppression deciding which findings pass.
    """

    frame_key: FrameKey
    displayed_key: FrameKey | None
    stored: StoredResult | None
    change: PromptChange | None
    compared_result: FrameResult | None
    compared_profile: ModelProfile | None
    task: RecognitionTask
    review_filter: ReviewFilter
