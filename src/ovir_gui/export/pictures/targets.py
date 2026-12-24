import os
from collections.abc import Iterable
from pathlib import Path

from .names import PictureNames


class ExportTargets:
    """
    Files one export writes: never the same file twice and never over an open media file.

    Files left by an earlier export are replaced; whatever else the directory holds is not touched.
    """

    def __init__(self, media_paths: Iterable[Path]) -> None:
        """
        Reserve the open media files.

        Parameters
        ----------
        media_paths : Iterable[Path]
            Open media files, which must be kept.
        """
        self._real_directories: dict[Path, str] = {}
        self._occupied: set[str] = {self._identity_of(path) for path in media_paths}
        self._claimed_paths: list[Path] = []

    @property
    def claimed_paths(self) -> tuple[Path, ...]:
        """
        Files reserved or announced so far, written or about to be.

        Returns
        -------
        tuple[Path, ...]
            Files in the order they were claimed or announced.
        """
        return tuple(self._claimed_paths)

    def claim(self, target: Path) -> Path:
        """
        Reserve a file to write.

        Parameters
        ----------
        target : Path
            Wanted file.

        Returns
        -------
        Path
            ``target``, or the file numbered next to it when the wanted one is reserved or an open media file.
        """
        candidate: Path = target
        number: int = 1
        while self._identity_of(candidate) in self._occupied:
            number += 1
            candidate = target.with_name(f"{target.stem}_{number}{target.suffix}")
        self._occupied.add(self._identity_of(candidate))
        self._claimed_paths.append(candidate)
        return candidate

    def announce(self, target: Path) -> Path:
        """
        Note a file about to be written under exactly this name, such as a label file, without reserving it.

        Parameters
        ----------
        target : Path
            File about to be written, so a cancelled export removes it even when it is only partly written.

        Returns
        -------
        Path
            ``target``.
        """
        self._claimed_paths.append(target)
        return target

    def _identity_of(self, path: Path) -> str:
        directory: Path = path.parent
        if directory not in self._real_directories:
            self._real_directories[directory] = os.path.realpath(directory)
        return PictureNames.folded(os.path.join(self._real_directories[directory], path.name))
