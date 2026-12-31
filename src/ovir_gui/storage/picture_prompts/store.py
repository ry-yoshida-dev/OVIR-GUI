import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

from file_handler import JsonFieldReader

from ...data_types import JsonValue
from ...prompting import ExemplarBox, ObjectMark, PicturePrompts
from ...results import RecognitionTask
from ..files.task_settings import TaskSettingsFile
from ..files.unreadable_file_namer import UnreadableFileNamer
from .codec import PicturePromptCodec


class PicturePromptStore:
    """
    Exemplar boxes and object marks drawn on the pictures for every task, remembered between runs.

    ``picture_prompts.json`` of a data directory looks like ``{"segmentation": {"exemplars": [...], "marks": [...]}}``
    in the form of ``PicturePromptCodec``. Entries that cannot be read are dropped one by one. The directory is created
    only when written to.
    """

    FILE_NAME: ClassVar[str] = "picture_prompts.json"

    def __init__(self, root_directory: Path) -> None:
        """
        Keep the drawings of a data directory.

        Parameters
        ----------
        root_directory : Path
            Data directory holding the file.
        """
        self._path: Path = root_directory / self.FILE_NAME
        self._file: TaskSettingsFile[PicturePrompts] = TaskSettingsFile(
            self._path, "picture prompts", self._prompts_of, self._content_of
        )

    def load(self) -> dict[RecognitionTask, PicturePrompts]:
        """
        Read the remembered drawings.

        Returns
        -------
        dict[RecognitionTask, PicturePrompts]
            Every readable drawing of every task; empty for a task without a readable entry.
        """
        return self._file.load({task: PicturePrompts() for task in RecognitionTask})

    def save(self, prompts: Mapping[RecognitionTask, PicturePrompts]) -> None:
        """
        Remember the drawings for the next run.

        Parameters
        ----------
        prompts : Mapping[RecognitionTask, PicturePrompts]
            Every drawing per task.

        Raises
        ------
        OSError
            If the data directory or the file cannot be written.
        """
        self._file.save(prompts)

    def keep_copy(self) -> Path:
        """
        Copy the file beside itself, e.g. before drawings are dropped with classes that could not be loaded.

        Returns
        -------
        Path
            The copy, ``<name>.unreadable-<time>`` as the classes it belongs to are named.

        Raises
        ------
        OSError
            If the file cannot be copied.
        """
        kept_path: Path = UnreadableFileNamer.get_kept_path(self._path)
        _ = shutil.copy2(self._path, kept_path)
        return kept_path

    @staticmethod
    def _prompts_of(content: dict[str, JsonValue]) -> PicturePrompts:
        exemplar_values: list[JsonValue] = JsonFieldReader.list_of(content.get("exemplars", []), "exemplars")
        mark_values: list[JsonValue] = JsonFieldReader.list_of(content.get("marks", []), "marks")
        exemplars: list[ExemplarBox] = []
        for value in exemplar_values:
            try:
                exemplars.append(PicturePromptCodec.exemplar_of(value))
            except (TypeError, ValueError):
                continue
        marks: dict[tuple[str, int | None, int], ObjectMark] = {}
        for value in mark_values:
            try:
                mark: ObjectMark = PicturePromptCodec.mark_of(value)
            except (TypeError, ValueError):
                continue
            marks[(str(mark.frame_key.path), mark.frame_key.frame_index, mark.object_id)] = mark
        return PicturePrompts(exemplars=tuple(exemplars), marks=tuple(marks.values()))

    @staticmethod
    def _content_of(prompts: PicturePrompts) -> JsonValue:
        return {
            "exemplars": [PicturePromptCodec.exemplar_entry(box) for box in prompts.exemplars],
            "marks": [PicturePromptCodec.mark_entry(mark) for mark in prompts.marks],
        }
