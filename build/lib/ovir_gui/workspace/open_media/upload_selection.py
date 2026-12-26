from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class UploadSelection:
    """
    Uploaded files picked for deletion.

    Attributes
    ----------
    paths : tuple[Path, ...]
        Files, as ``UploadStore.stored_files`` names them.
    byte_count : int
        Room they take, in bytes.
    is_closing_undoable : bool
        Whether undoing can open one of them again, which deleting them stops.
    """

    paths: tuple[Path, ...]
    byte_count: int
    is_closing_undoable: bool
