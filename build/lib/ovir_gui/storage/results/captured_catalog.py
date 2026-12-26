from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from ...inference import ModelProfile
from ...media import FrameKey
from ...result_library import StoredResult


@dataclass(frozen=True, eq=False)
class CapturedCatalog:
    """
    Results of one profile captured for writing.

    Stored results are never changed in place, so the captured tuples stay valid while the live results change; a
    media file whose results did not change since the previous capture keeps the very same tuple, which tells the
    writer it needs no writing.

    Attributes
    ----------
    profile : ModelProfile
        Profile of the results.
    revision : int
        ``ResultCatalog.revision`` when captured.
    media_revisions : Mapping[Path, int]
        ``ResultCatalog.revision_of`` of every media file when captured.
    media : Mapping[Path, tuple[tuple[FrameKey, StoredResult], ...]]
        Pictures of every media file holding results, with their results in frame order.
    """

    profile: ModelProfile
    revision: int
    media_revisions: Mapping[Path, int]
    media: Mapping[Path, tuple[tuple[FrameKey, StoredResult], ...]]
