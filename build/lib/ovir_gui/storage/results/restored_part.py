from dataclasses import dataclass

from ...media import FrameKey
from ...result_library import StoredResult


@dataclass(frozen=True)
class RestoredPart:
    """
    Pictures read back from one part of the results folder.

    Attributes
    ----------
    stored : tuple[tuple[FrameKey, StoredResult], ...]
        Pictures with their results, in the order of the part.
    is_complete : bool
        Whether every picture of the part was read back; False when results of changed media files were dropped, so
        the part needs to be written again.
    """

    stored: tuple[tuple[FrameKey, StoredResult], ...]
    is_complete: bool
