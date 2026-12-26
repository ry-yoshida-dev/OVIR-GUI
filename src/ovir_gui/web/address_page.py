import html
import os
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import ClassVar
from uuid import uuid4


class AddressPage:
    """
    Page only this user can read that sends the browser on to an address.

    A browser is started with what it opens as an argument, and on Linux every user of the machine can list the
    arguments of all programs. Opening this page instead keeps an address carrying the access token out of that list.
    """

    FILE_MODE: ClassVar[int] = 0o600

    @classmethod
    @contextmanager
    def written(cls, address: str, directory: Path) -> Generator[Path]:
        """
        Keep the page while a block runs.

        Parameters
        ----------
        address : str
            Address the browser is sent on to.
        directory : Path
            Existing directory the page is written to.

        Yields
        ------
        Path
            The page, removed when the block ends.

        Raises
        ------
        OSError
            If the page cannot be written.
        """
        path: Path = directory / f"open_{uuid4().hex}.html"
        target: str = html.escape(address)
        try:
            descriptor: int = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, cls.FILE_MODE)
            with open(descriptor, "w", encoding="utf-8") as page:
                _ = page.write(
                    f'<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={target}">'
                    + f'<title>OVIR</title><p><a href="{target}">Open OVIR</a></p>\n'
                )
            yield path
        finally:
            path.unlink(missing_ok=True)
