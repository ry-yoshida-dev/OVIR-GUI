from pathlib import Path
from typing import ClassVar

from ...data_types import JsonObject, JsonValue
from ...media import MediaCollection, MediaKind
from .server_folders import ServerFolders


class DirectoryBrowser:
    """
    Folders, images and videos on the server, listed so that the browser can choose what to open.

    The browser cannot see the file system of the server, e.g. of a remote machine reached over SSH, so the user
    picks server paths from these listings. Hidden entries are left out, and so are the parent, the links and the
    shortcuts leading outside the folders the browser may use. Entries whose name is not valid Unicode cannot be sent
    and are only counted.
    """

    HIDDEN_PREFIX: ClassVar[str] = "."

    def __init__(self, folders: ServerFolders, shortcuts: dict[str, Path]) -> None:
        """
        Choose the directories the user starts from.

        Parameters
        ----------
        folders : ServerFolders
            Folders the browser may use, and the one listed when no path is given.
        shortcuts : dict[str, Path]
            Named directories offered for quick access, e.g. the home and upload directories.
        """
        self._folders: ServerFolders = folders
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
            Absolute path, parent, sorted directory names, sorted files with their kind, the number of folders and
            files left out as their name is not valid Unicode, and the shortcuts.

        Raises
        ------
        NotADirectoryError
            If the path is not a directory.
        PermissionError
            If the path lies outside the folders the browser may use.
        OSError
            If the directory cannot be read.
        """
        resolved: Path = (directory or self._folders.start_directory).resolve()
        self._folders.require(resolved)
        if not resolved.is_dir():
            raise NotADirectoryError(f"Not a directory: {resolved}")
        directory_names: list[str] = []
        files: list[tuple[str, MediaKind]] = []
        unnameable_count: int = 0
        for entry in resolved.iterdir():
            if entry.name.startswith(self.HIDDEN_PREFIX):
                continue
            if entry.is_symlink() and not self._folders.contains(entry.resolve()):
                continue
            if entry.is_dir():
                if MediaCollection.is_nameable(entry):
                    directory_names.append(entry.name)
                else:
                    unnameable_count += 1
            elif entry.is_file():
                kind: MediaKind | None = MediaKind.of_path(entry)
                if kind is None:
                    continue
                if MediaCollection.is_nameable(entry):
                    files.append((entry.name, kind))
                else:
                    unnameable_count += 1
        shortcuts: list[JsonValue] = [
            {"name": name, "path": str(path.resolve())}
            for name, path in self._shortcuts.items()
            if self._folders.contains(path.resolve())
        ]
        directory_names_by_case: list[str] = sorted(directory_names, key=str.casefold)
        sorted_directory_names: list[JsonValue] = list[JsonValue](directory_names_by_case)
        sorted_files: list[JsonValue] = [
            {"name": name, "kind": kind.value} for name, kind in sorted(files, key=lambda file: file[0].casefold())
        ]
        return {
            "path": str(resolved),
            "parent": (
                None
                if resolved.parent == resolved or not self._folders.contains(resolved.parent)
                else str(resolved.parent)
            ),
            "directories": sorted_directory_names,
            "files": sorted_files,
            "unnameable_count": unnameable_count,
            "shortcuts": shortcuts,
        }
