from datetime import datetime
from pathlib import Path
from typing import ClassVar


class UnreadableFileNamer:
    """Names saved files that could not be loaded, keeping them beside their original name."""

    TIME_FORMAT: ClassVar[str] = "%Y%m%d-%H%M%S"

    @classmethod
    def get_kept_path(cls, path: Path) -> Path:
        """
        Name to keep an unreadable file or folder under.

        Parameters
        ----------
        path : Path
            File or folder that could not be loaded.

        Returns
        -------
        Path
            ``<name>.unreadable-<time>`` in the same folder.
        """
        return path.with_name(f"{path.name}.unreadable-{datetime.now().strftime(cls.TIME_FORMAT)}")
