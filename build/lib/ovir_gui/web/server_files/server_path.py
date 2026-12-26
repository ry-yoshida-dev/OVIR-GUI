from pathlib import Path


class ServerPath:
    """Path on the server typed by the user or sent by an embedding page."""

    @staticmethod
    def resolved(text: str) -> Path:
        """
        Absolute path without ``~``, relative parts or symbolic links, as open media files are named.

        ``~name`` must name an existing home folder on every system; Windows would otherwise guess one beside the
        home folder of the current user.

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
        """
        path: Path = Path(text.strip())
        message: str = f"{text.strip()} names the home directory of an unknown user."
        try:
            expanded: Path = path.expanduser()
        except RuntimeError as error:
            raise ValueError(message) from error
        first_part: str = path.parts[0] if path.parts else ""
        if first_part.startswith("~") and first_part != "~" and not Path(first_part).expanduser().is_dir():
            raise ValueError(message)
        return expanded.resolve()
