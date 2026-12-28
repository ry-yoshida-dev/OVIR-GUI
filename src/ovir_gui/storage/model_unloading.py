from pathlib import Path
from typing import ClassVar

from file_handler import JsonFieldReader

from ..data_types import JsonValue
from .files.lenient_json import LenientJsonFile


class ModelUnloadingStore:
    """
    Minutes without inference after which the loaded model is unloaded, remembered between runs.

    ``model_unloading.json`` of a data directory looks like ``{"idle_minutes": 15}``; ``null`` keeps the model loaded.
    The directory is created only when written to.
    """

    FILE_NAME: ClassVar[str] = "model_unloading.json"
    KEY: ClassVar[str] = "idle_minutes"

    def __init__(self, root_directory: Path) -> None:
        """
        Keep the unloading choice of a data directory.

        Parameters
        ----------
        root_directory : Path
            Data directory holding the file.
        """
        self._file: LenientJsonFile = LenientJsonFile(root_directory / self.FILE_NAME)

    def load(self) -> int | None:
        """
        Read the remembered minutes.

        Returns
        -------
        int | None
            Remembered minutes; ``None`` when the model stays loaded, nothing is stored or it cannot be read.
        """
        content: dict[str, JsonValue] | None = self._file.read_object("model unloading")
        if content is None or content.get(self.KEY) is None:
            return None
        try:
            minutes: int = JsonFieldReader.integer_of(content[self.KEY], self.KEY)
        except (TypeError, ValueError):
            return None
        return minutes if minutes > 0 else None

    def save(self, idle_minutes: int | None) -> None:
        """
        Remember the minutes for the next run.

        Parameters
        ----------
        idle_minutes : int | None
            Minutes without inference before unloading; ``None`` keeps the model loaded.

        Raises
        ------
        OSError
            If the data directory or the file cannot be written.
        """
        self._file.write({self.KEY: idle_minutes})
