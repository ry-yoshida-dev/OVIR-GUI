import re
import time
from pathlib import Path
from typing import ClassVar


class AbandonedPartialRemover:
    """
    Deletes partial files whose writing was cut off, such as by a crash, so that nothing removed them.

    The server may already be writing new ones, so a file counts as abandoned only once it has not been written to for
    ``ABANDONED_SECONDS``.
    """

    ABANDONED_SECONDS: ClassVar[float] = 60.0

    @classmethod
    def remove(cls, directory: Path, name_pattern: re.Pattern[str]) -> int:
        """
        Delete the abandoned partial files in a folder and the folders below it.

        Parameters
        ----------
        directory : Path
            Folder to look through; one that does not exist holds none.
        name_pattern : re.Pattern[str]
            Pattern the whole name of a partial file matches.

        Returns
        -------
        int
            Number of files deleted.

        Raises
        ------
        OSError
            If a file cannot be read or deleted.
        """
        if not directory.is_dir():
            return 0
        latest_time: float = time.time() - cls.ABANDONED_SECONDS
        removed_count: int = 0
        for path in list(directory.rglob(".*")):
            if name_pattern.fullmatch(path.name) is None or not path.is_file():
                continue
            if path.stat().st_mtime <= latest_time:
                path.unlink(missing_ok=True)
                removed_count += 1
        return removed_count
