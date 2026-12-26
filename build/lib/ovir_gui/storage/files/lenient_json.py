from pathlib import Path

from file_handler import JsonFile

from ...data_types import JsonObject, JsonValue


class LenientJsonFile:
    """
    JSON object of settings stored in one file, read as absent when the file is missing or damaged.

    Settings fall back to their defaults instead of stopping the start of the application, and the next save replaces
    a damaged file.
    """

    def __init__(self, path: Path) -> None:
        """
        Name the file; it is not read yet.

        Parameters
        ----------
        path : Path
            Location of the file.
        """
        self._file: JsonFile = JsonFile(path)

    def read_object(self, description: str) -> JsonObject | None:
        """
        Read the stored object.

        Parameters
        ----------
        description : str
            What the object holds, used in error messages of the field checks.

        Returns
        -------
        JsonObject | None
            The object; ``None`` when the file is missing, unreadable, not JSON or not an object.
        """
        try:
            return self._file.read_object(description)
        except (OSError, ValueError, TypeError, RecursionError):
            return None

    def write(self, content: JsonValue) -> None:
        """
        Replace the file with a JSON document, creating its directory when missing.

        Parameters
        ----------
        content : JsonValue
            Document to store.

        Raises
        ------
        ValueError
            If a number is NaN or infinite, which JSON cannot express.
        OSError
            If the directory or the file cannot be written.
        """
        self._file.write(content)
