from dataclasses import dataclass

from ...export import ExportStep
from ...media import MediaKind


@dataclass(frozen=True)
class ExportActivity:
    """
    Export being written now.

    Attributes
    ----------
    media_kind : MediaKind
        Whether the images or the videos are exported, telling which Export button it replaces.
    step : ExportStep
        Stage and count reached.
    is_cancelling : bool
        Whether the user cancelled it and it has not stopped yet.
    """

    media_kind: MediaKind
    step: ExportStep
    is_cancelling: bool
