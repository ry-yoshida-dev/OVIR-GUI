from collections.abc import Sequence
from pathlib import Path

from .server_path import ServerPath


class ServerFolders:
    """
    Folders of the server whose files the browser may list, open and export into.

    Without root folders every folder may be used. With them, only the root folders, the folders inside them and the
    folders added with ``allow``, such as the upload directory, may; the paths given on the command line and the media
    of the last session were chosen by whoever started the server and are not checked.
    """

    def __init__(self, working_directory: Path, root_directories: Sequence[Path] = ()) -> None:
        """
        Choose the folders the browser may use.

        Parameters
        ----------
        working_directory : Path
            Directory the server was started in, where browsing and exports start when it may be used.
        root_directories : Sequence[Path], optional
            Folders the browser is limited to; every folder may be used when empty.
        """
        self._working_directory: Path = working_directory.resolve()
        self._root_directories: tuple[Path, ...] = tuple(directory.resolve() for directory in root_directories)
        self._allowed_directories: list[Path] = list(self._root_directories)

    @property
    def root_directories(self) -> tuple[Path, ...]:
        """
        Folders the browser is limited to.

        Returns
        -------
        tuple[Path, ...]
            Resolved root folders; empty when every folder may be used.
        """
        return self._root_directories

    @property
    def start_directory(self) -> Path:
        """
        Folder browsing and exports start from.

        Returns
        -------
        Path
            The working directory when it may be used, otherwise the first root folder.
        """
        if self.contains(self._working_directory):
            return self._working_directory
        return self._root_directories[0]

    def allow(self, directory: Path) -> None:
        """
        Let the browser use one more folder, e.g. the upload directory, without making it a root folder.

        Parameters
        ----------
        directory : Path
            Folder to allow with the folders inside it.
        """
        self._allowed_directories.append(directory.resolve())

    def contains(self, path: Path) -> bool:
        """
        Whether the browser may use a path.

        Parameters
        ----------
        path : Path
            Resolved path.

        Returns
        -------
        bool
            True without root folders, or when the path is an allowed folder or inside one.
        """
        if not self._root_directories:
            return True
        return any(path.is_relative_to(directory) for directory in self._allowed_directories)

    def resolved(self, text: str) -> Path:
        """
        Resolve a path sent by the browser, refusing one outside the folders it may use.

        Parameters
        ----------
        text : str
            Path as written; surrounding spaces are dropped.

        Returns
        -------
        Path
            Resolved path, whether or not it exists.

        Raises
        ------
        ValueError
            If it starts with the home directory of an unknown user.
        PermissionError
            If it lies outside the folders the browser may use.
        """
        path: Path = ServerPath.resolved(text)
        self.require(path)
        return path

    def require(self, path: Path) -> None:
        """
        Refuse a path outside the folders the browser may use.

        Parameters
        ----------
        path : Path
            Resolved path.

        Raises
        ------
        PermissionError
            If it lies outside the folders the browser may use.
        """
        if not self.contains(path):
            raise PermissionError(f"{path} is outside the folders this server lets you use (--root).")
