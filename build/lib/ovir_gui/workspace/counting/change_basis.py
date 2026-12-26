from dataclasses import dataclass

from ...inference import ModelProfile
from ...media import MediaItem, MediaStamp
from ...prompting import FramePrompt, PromptSignature


@dataclass(frozen=True)
class ChangeBasis:
    """
    What decides, besides the stored results, whether the shown results of one media file are outdated.

    Attributes
    ----------
    item : MediaItem
        The file.
    profile : ModelProfile | None
        Shown profile.
    class_signature : PromptSignature
        What the classes query.
    drawings : FramePrompt
        What is drawn on the file.
    stamp : MediaStamp | None
        Last known stamp of the file.
    """

    item: MediaItem
    profile: ModelProfile | None
    class_signature: PromptSignature
    drawings: FramePrompt
    stamp: MediaStamp | None
