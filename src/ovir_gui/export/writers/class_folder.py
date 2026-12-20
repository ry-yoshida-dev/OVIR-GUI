import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from file_handler import FileName

from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem


class ClassFolderWriter:
    """
    Copies every classified picture into a folder named after each of its exported classes.

    A picture without one goes to ``_unlabeled``. A multi-label picture is copied once per class. Copies an earlier
    export left under the same names are replaced; the sources are never touched.
    """

    UNLABELED_DIRECTORY_NAME: ClassVar[str] = "_unlabeled"

    def write(self, items: Sequence[ExportItem], pictures: PictureFiles, directory: Path) -> tuple[Path, ...]:
        """
        Copy the pictures.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures.
        pictures : PictureFiles
            Image file of every picture.
        directory : Path
            Output directory.

        Returns
        -------
        tuple[Path, ...]
            Written files.
        """
        written: list[Path] = []
        for item in items:
            source: Path | None = pictures.path_of(item.frame_key)
            if source is None:
                continue
            folder_names: tuple[str, ...] = (
                tuple(FileName.cleaned(label) for label in item.labels)
                if item.labels
                else (self.UNLABELED_DIRECTORY_NAME,)
            )
            for folder_name in dict.fromkeys(folder_names):
                target: Path = pictures.targets.claim(directory / folder_name / source.name)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                written.append(target)
        return tuple(written)
