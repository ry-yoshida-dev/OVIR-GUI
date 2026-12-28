import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from file_handler import FileNameSanitizer

from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem
from ..progress import ExportProgress


class ClassFolderWriter:
    """
    Copies every classified picture into a folder named after each of its exported classes.

    A picture without one goes to ``_unlabeled``. A multi-label picture is copied once per class. Copies an earlier
    export left under the same names are replaced, those in the folders of other classes are left to ``PlacedCopies``;
    the sources are never touched.
    """

    UNLABELED_DIRECTORY_NAME: ClassVar[str] = "_unlabeled"

    def __init__(self, progress: ExportProgress | None = None) -> None:
        """
        Write as a part of an export.

        Parameters
        ----------
        progress : ExportProgress | None, optional
            Progress of the export, stopping it once cancelled; ``None`` follows nothing.
        """
        self._progress: ExportProgress = progress or ExportProgress()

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

        Raises
        ------
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        written: list[Path] = []
        for item in items:
            source: Path | None = pictures.path_of(item.frame_key)
            if source is None:
                continue
            folder_names: tuple[str, ...] = (
                tuple(FileNameSanitizer.cleaned(label) for label in item.labels)
                if item.labels
                else (self.UNLABELED_DIRECTORY_NAME,)
            )
            for folder_name in dict.fromkeys(folder_names):
                self._progress.check()
                target: Path = pictures.targets.claim(directory / folder_name / source.name)
                with pictures.targets.writing(target) as partial:
                    shutil.copyfile(source, partial)
                pictures.place(item.frame_key, target)
                written.append(target)
        return tuple(written)
