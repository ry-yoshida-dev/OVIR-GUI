from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from ...media import FrameKey
from ...result_library import StoredResult


@dataclass(frozen=True, eq=False)
class WrittenMedia:
    """
    Results of one media file of one profile as the results folder holds them.

    Attributes
    ----------
    stored : tuple[tuple[FrameKey, StoredResult], ...]
        Captured pictures last written; the writer compares the next capture with it by identity. Empty when not
        known, e.g. after loading, so that the parts are compared one by one.
    parts : Mapping[Path, tuple[tuple[FrameKey, StoredResult], ...]]
        Pictures of every part file, by its path in the folder; empty pictures for a part that has to be written again.
    """

    stored: tuple[tuple[FrameKey, StoredResult], ...]
    parts: Mapping[Path, tuple[tuple[FrameKey, StoredResult], ...]]
