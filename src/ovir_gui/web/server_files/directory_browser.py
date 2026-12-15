from pathlib import Path
from typing import ClassVar

from ...data_types import JsonObject, JsonValue
from ...media import MediaKind


class DirectoryBrowser:
    """
    Folders, images and videos on the server, listed so that the browser can choose what to open.

    The browser cannot see the file system of the server, e.g. of a remote machine reached over SSH, so the user
    picks server paths from these listings. Hidden entries are left out.
    """

    HIDDEN_PREFIX: ClassVar[str] = "."

    def __init__(self, start_directory: Path, shortcuts: dict[str, Path]) -> None:
        """
        Choose the directories the user starts from.

        Parameters
        ----------
        start_directory : Path
            Directory listed when no path is given.
        shortcuts : dict[str, Path]
            Named directories offered for quick access, e.g. the home and upload directories.
        """
        self._start_directory: Path = start_directory
        self._shortcuts: dict[str, Path] = shortcuts

    def listing_of(self, directory: Path | None) -> JsonObject:
        """
        Sub-directories and supported image and video files of one directory.

        Parameters
        ----------
        directory : Path | None
            Directory to list; the start directory when ``None``.

        Returns
        -------
        JsonObject
            Absolute path, parent, sorted directory names, sorted files with their kind, and the shortcuts.

        Raises
        ------
        NotADirectoryError
            If the path is not a directory.
        OSError
            If the directory cannot be read.
        """
        resolved: Path = (directory or self._start_directory).resolve()
        if not resolved.is_dir():
            raise NotADirectoryError(f"Not a directory: {resolved}")
        directory_names: list[str] = []
        files: list[tuple[str, MediaKind]] = []
        for entry in resolved.iterdir():
            if entry.name.startswith(self.HIDDEN_PREFIX):
                continue
            if entry.is_dir():
                directory_names.append(entry.name)
            elif entry.is_file():
                kind: MediaKind | None = MediaKind.of_path(entry)
                if kind is not None:
                    files.append((entry.name, kind))
        shortcuts: list[JsonValue] = [
            {"name": name, "path": str(path.resolve())} for name, path in self._shortcuts.items()
        ]
        directory_names_by_case: list[str] = sorted(directory_names, key=str.casefold)
        sorted_directory_names: list[JsonValue] = list[JsonValue](directory_names_by_case)
        sorted_files: list[JsonValue] = [
            {"name": name, "kind": kind.value} for name, kind in sorted(files, key=lambda file: file[0].casefold())
        ]
        return {
            "path": str(resolved),
            "parent": None if resolved.parent == resolved else str(resolved.parent),
            "directories": sorted_directory_names,
            "files": sorted_files,
            "shortcuts": shortcuts,
        }
