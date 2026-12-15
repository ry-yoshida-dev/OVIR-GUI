from pathlib import Path
from typing import ClassVar

from ..results import RecognitionTask
from ..vocabulary import ClassListFile
from .class_sets.archive import ClassSetArchive
from .class_sets.classes import ClassSet


class ClassListStore:
    """
    Classes of every task in the last run, remembered with their reference images in a data directory.

    Each task keeps its classes in the class set archive ``last_classes_<task>.ovirset``, so that its prompts and
    reference images are restored at the next start. Earlier versions wrote only the prompts, to
    ``last_classes_<task>.txt``; that list is read until the archive is first written. The directory is created only
    when written to.
    """

    FILE_STEM_PREFIX: ClassVar[str] = "last_classes_"
    LIST_SUFFIX: ClassVar[str] = ".txt"

    def __init__(self, root_directory: Path) -> None:
        """
        Keep the class lists of a data directory.

        Parameters
        ----------
        root_directory : Path
            Data directory holding the remembered classes.
        """
        self._root_directory: Path = root_directory

    def load(self, task: RecognitionTask) -> ClassSet | None:
        """
        Read the classes of one task remembered from the last run.

        Parameters
        ----------
        task : RecognitionTask
            Task the classes belong to.

        Returns
        -------
        ClassSet | None
            Classes in class id order with their reference images, or ``None`` when nothing has been remembered or the
            file is unreadable.
        """
        archive: ClassSetArchive = ClassSetArchive(self._path_of(task, ClassSetArchive.SUFFIX))
        class_list: ClassListFile = ClassListFile(self._path_of(task, self.LIST_SUFFIX))
        try:
            if archive.path.is_file():
                return archive.read()
            return ClassSet(class_list.read()) if class_list.path.is_file() else None
        except (OSError, ValueError):
            return None

    def save(self, task: RecognitionTask, class_set: ClassSet) -> None:
        """
        Remember the classes of one task for the next run.

        Parameters
        ----------
        task : RecognitionTask
            Task the classes belong to.
        class_set : ClassSet
            Classes in class id order with their reference images.

        Raises
        ------
        OSError
            If the data directory or the file cannot be written.
        """
        ClassSetArchive(self._path_of(task, ClassSetArchive.SUFFIX)).write(class_set)
        self._path_of(task, self.LIST_SUFFIX).unlink(missing_ok=True)

    def _path_of(self, task: RecognitionTask, suffix: str) -> Path:
        return self._root_directory / f"{self.FILE_STEM_PREFIX}{task.value}{suffix}"
