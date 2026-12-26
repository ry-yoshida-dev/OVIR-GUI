from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SetAsideParts:
    """
    Damaged parts moved out of the results folder while the others were loaded.

    Attributes
    ----------
    directory : Path
        Folder they were moved to, ``<name>.unreadable-<time>`` beside the results folder.
    part_paths : tuple[Path, ...]
        Moved files, relative to ``directory`` as they were to the results folder.
    """

    directory: Path
    part_paths: tuple[Path, ...]
