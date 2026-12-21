from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ResultTableShape:
    """
    What the result table lists, whose change sends the whole table again.

    Attributes
    ----------
    profile_key : str | None
        Key of the shown profile; ``None`` when no results are shown.
    task : str
        Task of the shown profile, or of the workspace when no results are shown.
    paths : tuple[Path, ...]
        Open files, in list order.
    """

    profile_key: str | None
    task: str
    paths: tuple[Path, ...]
