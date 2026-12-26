from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from .class_definition import ClassDefinition


@dataclass(frozen=True)
class ClassListFile:
    """
    Plain-text class list with one class per line.

    A line is a class name, as in YOLO ``classes.txt`` or Darknet ``.names`` files, or a class name followed by its
    phrases, ``car: car, suv, taxi``. Blank lines and the byte order mark Windows editors write are skipped. The file
    is read only when asked.

    Attributes
    ----------
    path : Path
        Location of the file.
    """

    ENCODING: ClassVar[str] = "utf-8-sig"

    path: Path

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
        lines: list[str] = self.path.read_text(encoding=self.ENCODING).splitlines()
        return tuple(ClassDefinition.parse(line) for line in lines if line.strip())
