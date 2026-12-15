from pathlib import Path


class ServerPath:
    """Path on the server typed by the user or sent by an embedding page."""

    @staticmethod
    def resolved(text: str) -> Path:
        """
        Absolute path without ``~``, relative parts or symbolic links, as open media files are named.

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
        try:
            return path.expanduser().resolve()
        except RuntimeError as error:
            raise ValueError(f"{text.strip()} names the home directory of an unknown user.") from error
