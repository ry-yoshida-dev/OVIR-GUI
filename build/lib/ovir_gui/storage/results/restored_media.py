from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from ...inference import ModelProfile
from ...media import FrameKey
from ...result_library import StoredResult
from .set_aside_parts import SetAsideParts


@dataclass(frozen=True, eq=False)
class RestoredMedia:
    """
    Saved results of some media files, read from the results folder before they are added to the live results.

    Attributes
    ----------
    pictures : Mapping[ModelProfile, tuple[tuple[FrameKey, StoredResult], ...]]
        Pictures of the unchanged and unreachable media files with their results, by profile.
    set_aside_parts : SetAsideParts | None
        Damaged parts left out; ``None`` when no part was damaged.
    unread_paths : frozenset[Path]
        Media files some of whose results could not be read for now, e.g. while another program holds them. They stay
        in the results folder and are read when the file is opened again.
    replaced_parts : SetAsideParts | None
        Parts that could not be read for now and were moved out, as newer results needed their names; ``None`` when no
        part was.
    """

    pictures: Mapping[ModelProfile, tuple[tuple[FrameKey, StoredResult], ...]]
    set_aside_parts: SetAsideParts | None
    unread_paths: frozenset[Path] = frozenset()
    replaced_parts: SetAsideParts | None = None
