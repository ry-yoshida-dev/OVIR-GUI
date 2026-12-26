from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from ...export import ExportItem
from ...media import FrameKey, MediaItem
from ...results import RecognitionTask


@dataclass(frozen=True, eq=False)
class ExportPreviewSource:
    """
    What a label preview is written from, gathered on the owning thread.

    Attributes
    ----------
    select_items : Callable[[], list[ExportItem]]
        Selects the findings of the exported pictures, on any thread.
    task : RecognitionTask
        Task of the results.
    class_names : tuple[str, ...]
        Current classes in id order.
    shown_key : FrameKey | None
        Picture shown in the viewer.
    media : Mapping[Path, MediaItem]
        Open media.
    """

    select_items: Callable[[], list[ExportItem]]
    task: RecognitionTask
    class_names: tuple[str, ...]
    shown_key: FrameKey | None
    media: Mapping[Path, MediaItem]
