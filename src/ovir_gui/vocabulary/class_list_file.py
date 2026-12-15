from pathlib import Path
from typing import ClassVar

from .class_definition import ClassDefinition


class ClassListFile:
    """
    Plain-text class list with one class per line.

    A line is a class name, as in YOLO ``classes.txt`` or Darknet ``.names`` files, or a class name followed by its
    phrases, ``car: car, suv, taxi``. Blank lines and the byte order mark Windows editors write are skipped.
    """

    ENCODING: ClassVar[str] = "utf-8-sig"

    def __init__(self, path: Path) -> None:
        """
        Point to the file without reading it.

        Parameters
        ----------
        path : Path
            Location of the file.
        """
        self._path: Path = path

    @property
    def path(self) -> Path:
        """
        Location of the file.

        Returns
        -------
        Path
            Path given at construction.
        """
        return self._path

    def read(self) -> tuple[ClassDefinition, ...]:
        """
        Read the classes.

        Returns
        -------
        tuple[ClassDefinition, ...]
            One class per non-blank line, in file order.

        Raises
        ------
        OSError
            If the file cannot be read.
        UnicodeDecodeError
            If the file is not UTF-8 text.
        ValueError
            If a line is not a valid class.
        """
        lines: list[str] = self._path.read_text(encoding=self.ENCODING).splitlines()
        return tuple(ClassDefinition.parse(line) for line in lines if line.strip())
