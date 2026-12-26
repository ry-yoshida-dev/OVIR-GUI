import contextlib
import hashlib
import json
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import ClassVar

from ..data_types import JsonValue
from ..media import FrameKey
from .choices.format import ExportFormat
from .pictures.targets import ExportTargets


class PlacedCopies:
    """
    Files an output directory holds of every picture, for formats sorting them into folders by class.

    A picture exported again after its class changed goes to another folder, and its earlier copy would go on
    presenting it as the earlier class. The files of each picture are therefore listed in a hidden file of the output
    directory, and those no longer written for a picture exported again are removed. Files changed since, open media
    files and the files of pictures not exported this time are kept.

    The list names pictures by a digest, so that an output directory passed on tells nothing of the folders the
    pictures came from.
    """

    FILE_NAME: ClassVar[str] = ".ovir_gui_copies.json"
    FORMATS: ClassVar[frozenset[ExportFormat]] = frozenset({ExportFormat.CLASS_FOLDERS, ExportFormat.CROPPED_OBJECTS})

    def __init__(self, directory: Path, export_format: ExportFormat) -> None:
        """
        Read what earlier exports of a format left in a directory.

        Parameters
        ----------
        directory : Path
            Output directory.
        export_format : ExportFormat
            Format sorting pictures by class; the files of other formats are not looked at.
        """
        self._directory: Path = directory
        self._format_name: str = export_format.value
        self._listed: dict[str, dict[str, dict[str, list[int]]]] = self._read(directory / self.FILE_NAME)

    def update(
        self, placed: Mapping[FrameKey, Sequence[Path]], exported_keys: Collection[FrameKey], targets: ExportTargets
    ) -> tuple[int, int]:
        """
        List the files of a finished export and remove the outdated ones of its pictures.

        Parameters
        ----------
        placed : Mapping[FrameKey, Sequence[Path]]
            Files written for every picture that has one.
        exported_keys : Collection[FrameKey]
            Pictures exported this time, those without a file included.
        targets : ExportTargets
            Files the export wrote and open media files, which are kept.

        Returns
        -------
        tuple[int, int]
            Outdated files removed, and outdated files kept because they were changed since or cannot be removed.

        Raises
        ------
        OSError
            If the list cannot be written.
        """
        pictures: dict[str, dict[str, list[int]]] = self._listed.setdefault(self._format_name, {})
        outdated: dict[Path, list[int]] = {}
        for frame_key in exported_keys:
            digest: str = self._digest_of(frame_key)
            files: dict[str, list[int]] = {
                path.relative_to(self._directory).as_posix(): self._state_of(path) for path in placed.get(frame_key, ())
            }
            for name, state in pictures.get(digest, {}).items():
                path: Path = self._directory / name
                if name in files or not self._is_inside(name) or not path.is_file() or targets.is_taken(path):
                    continue
                outdated[path] = state
                files[name] = state
            pictures[digest] = files
        # Written before anything is removed: a full disk fails the export, which must not cost the earlier files.
        with targets.writing(self._directory / self.FILE_NAME) as partial:
            partial.write_text(json.dumps(self._listed, separators=(",", ":")), encoding="utf-8")
        removed_count: int = sum(self._is_removed(path, state) for path, state in outdated.items())
        return removed_count, len(outdated) - removed_count

    def _is_removed(self, path: Path, state: list[int]) -> bool:
        try:
            if self._state_of(path) != state:
                return False
            path.unlink()
        except OSError:
            return False
        # Readers of class folders take an empty folder for a class.
        with contextlib.suppress(OSError):
            path.parent.rmdir()
        return True

    def _is_inside(self, name: str) -> bool:
        relative: PurePosixPath = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or len(relative.parts) < 2:
            return False
        return (self._directory / name).parent.resolve().is_relative_to(self._directory.resolve())

    @staticmethod
    def _state_of(path: Path) -> list[int]:
        status = path.stat()
        return [status.st_size, status.st_mtime_ns]

    @staticmethod
    def _digest_of(frame_key: FrameKey) -> str:
        return hashlib.sha256(f"{frame_key.path}\0{frame_key.frame_index}".encode()).hexdigest()[:32]

    @staticmethod
    def _read(path: Path) -> dict[str, dict[str, dict[str, list[int]]]]:
        try:
            document: JsonValue = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        listed: dict[str, dict[str, dict[str, list[int]]]] = {}
        for format_name, pictures in (document if isinstance(document, dict) else {}).items():
            for digest, files in (pictures if isinstance(pictures, dict) else {}).items():
                listed.setdefault(format_name, {})[digest] = {
                    name: [number for number in state if isinstance(number, int)]
                    for name, state in (files if isinstance(files, dict) else {}).items()
                    if isinstance(state, list)
                }
        return listed
