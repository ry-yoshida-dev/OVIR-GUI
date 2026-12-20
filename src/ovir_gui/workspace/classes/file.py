from collections.abc import Callable
from pathlib import Path

from ...storage import ClassSet, ClassSetArchive
from ...vocabulary import ClassDefinition, ClassListFile
from .workbench import ClassWorkbench


class ClassFile:
    """
    File the user loads classes from: a class set archive with its reference images, or a plain class list.

    It is read apart from the workspace, off the owning thread if need be, into the edit that replaces the classes
    with what it holds.
    """

    def __init__(self, path: Path) -> None:
        """
        Point to the file without reading it.

        Parameters
        ----------
        path : Path
            ``.ovirset`` archive, or any other file read as a class list.
        """
        self._path: Path = path

    def read_edit(self) -> Callable[[ClassWorkbench], None]:
        """
        Read the file into the edit applying it to the classes of the current task.

        A class set replaces every class and reference image and belongs to no saved set; a class list replaces the
        classes and keeps the reference images of the classes it names.

        Returns
        -------
        Callable[[ClassWorkbench], None]
            Edit for ``Workspace.edit_classes``.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not a valid class set or class list.
        """
        path: Path = self._path
        if ClassSetArchive.is_archive_path(path):
            archived: ClassSet = ClassSetArchive(path).read()
            return lambda bench: bench.apply_class_set(archived, path.name, "")
        listed: tuple[ClassDefinition, ...] = ClassListFile(path).read()
        return lambda bench: bench.apply_class_list(listed, path.name)
