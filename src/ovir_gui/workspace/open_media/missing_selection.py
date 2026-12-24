from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MissingFileSelection:
    """
    Media files that no longer exist although results of them are saved, picked for deleting those results.

    Attributes
    ----------
    serial : int
        Number of the search that found them, naming what the user was asked about.
    paths : tuple[Path, ...]
        Missing files, sorted.
    byte_count : int
        Room their results take, in bytes.
    """

    serial: int
    paths: tuple[Path, ...]
    byte_count: int

    @property
    def folders(self) -> tuple[Path, ...]:
        """
        Folders the files were in.

        Returns
        -------
        tuple[Path, ...]
            Each folder once, the one with the most missing files first.
        """
        counts: dict[Path, int] = {}
        for path in self.paths:
            counts[path.parent] = counts.get(path.parent, 0) + 1
        return tuple(sorted(counts, key=lambda folder: (-counts[folder], folder)))
