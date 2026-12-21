from collections.abc import Callable
from pathlib import Path

from PIL import Image

from ...results import RecognitionTask
from ...storage import ClassSet, ClassSetEntry, ClassSetStore
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from .workbench import ClassWorkbench


class SavedClassSets:
    """
    Class sets the user saved in the data directory, shared by every task.

    Reading and writing the files holds the pixels of their reference images, so those methods may run off the owning
    thread; the others change what the views show and run on it. Changing which sets are saved tells the views.
    """

    def __init__(
        self,
        store: ClassSetStore,
        workbench: ClassWorkbench,
        notifier: StatusNotifier,
    ) -> None:
        """
        Connect the saved sets to the classes they are saved from and loaded into.

        Parameters
        ----------
        store : ClassSetStore
            Files of the saved sets.
        workbench : ClassWorkbench
            Classes of every task, tied to the set they were last saved as or loaded from.
        notifier : StatusNotifier
            Views told when the saved sets change.
        """
        self._store: ClassSetStore = store
        self._workbench: ClassWorkbench = workbench
        self._notifier: StatusNotifier = notifier

    @property
    def names(self) -> tuple[str, ...]:
        """
        Names of the saved sets.

        Returns
        -------
        tuple[str, ...]
            Names sorted regardless of case.
        """
        return self._store.class_set_names

    @property
    def directory(self) -> Path:
        """
        Folder holding the saved sets.

        Returns
        -------
        Path
            Folder of the data directory, whether or not it exists yet.
        """
        return self._store.class_set_directory

    def entries(self) -> tuple[ClassSetEntry, ...]:
        """
        Read every saved set's save time and counts; may run off the owning thread.

        Returns
        -------
        tuple[ClassSetEntry, ...]
            Entries sorted by name regardless of case; unreadable files are listed without a summary.
        """
        return self._store.entries

    def read(self, name: str) -> ClassSet:
        """
        Read a saved set; may run off the owning thread.

        Parameters
        ----------
        name : str
            Set name.

        Returns
        -------
        ClassSet
            Classes with their phrases and reference boxes.

        Raises
        ------
        ValueError
            If the name is not usable or the file is not a valid class set.
        OSError
            If the file cannot be read.
        """
        return self._store.read_class_set(name)

    def read_edit(self, name: str) -> Callable[[ClassWorkbench], None]:
        """
        Read a saved set into the edit loading it as the classes of the current task; may run off the owning thread.

        Parameters
        ----------
        name : str
            Set name; the loaded classes belong to this set.

        Returns
        -------
        Callable[[ClassWorkbench], None]
            Edit for ``Workspace.edit_classes``.

        Raises
        ------
        ValueError
            If the name is not usable or the file is not a valid class set.
        OSError
            If the file cannot be read.
        """
        class_set: ClassSet = self.read(name)
        return lambda bench: bench.apply_class_set(class_set, name, name)

    def read_reference_image(self, name: str, digest: str) -> Image.Image:
        """
        Read the pixels of one reference image of a saved set; may run off the owning thread.

        Parameters
        ----------
        name : str
            Set name.
        digest : str
            Digest of the reference image.

        Returns
        -------
        Image.Image
            Pixels of the reference image.

        Raises
        ------
        ValueError
            If the name is not usable, the file is not a valid class set or it holds no such reference image.
        OSError
            If the file cannot be read.
        """
        return self._store.read_reference_image(name, digest)

    def file_of(self, name: str) -> Path:
        """
        File of a saved set, e.g. to download it.

        Parameters
        ----------
        name : str
            Set name.

        Returns
        -------
        Path
            Existing ``.ovirset`` file.

        Raises
        ------
        KeyError
            If no set of this name is saved.
        ValueError
            If the name is not usable as a file name.
        """
        path: Path = self._store.path_of(name)
        if not path.is_file():
            raise KeyError(f"No class set named '{name}'.")
        return path

    def classes_of(self, task: RecognitionTask) -> ClassSet:
        """
        Classes of a task as they would be saved.

        Parameters
        ----------
        task : RecognitionTask
            Task whose classes are saved.

        Returns
        -------
        ClassSet
            Classes with their phrases and reference boxes.
        """
        return self._workbench.class_set_of(task)

    def write(self, name: str, class_set: ClassSet) -> None:
        """
        Save classes as a set, replacing one of the same name; may run off the owning thread.

        Follow it with ``remember_saved`` on the owning thread.

        Parameters
        ----------
        name : str
            Set name.
        class_set : ClassSet
            Classes from ``classes_of``.

        Raises
        ------
        ValueError
            If the name is not usable as a file name.
        OSError
            If the set cannot be written.
        """
        self._store.write_class_set(name, class_set)

    def remember_saved(self, task: RecognitionTask, name: str, saved: ClassSet) -> None:
        """
        Tie the classes of a task to the set they were written as.

        Parameters
        ----------
        task : RecognitionTask
            Task whose classes were written.
        name : str
            Set name.
        saved : ClassSet
            Classes written; classes changed since then count as edited.
        """
        self._workbench.remember_saved(task, name, saved)
        self._changed()

    def rename(self, name: str, new_name: str) -> None:
        """
        Rename a saved set; the classes of every task stay tied to it under its new name.

        Parameters
        ----------
        name : str
            Current set name.
        new_name : str
            New set name.

        Raises
        ------
        ValueError
            If a name is not usable or the new name is taken.
        OSError
            If the file cannot be renamed.
        """
        self._store.rename_class_set(name, new_name)
        self._workbench.follow_renamed_class_set(name, new_name)
        self._changed()

    def delete(self, name: str) -> None:
        """
        Delete a saved set.

        Parameters
        ----------
        name : str
            Set name.

        Raises
        ------
        ValueError
            If the name is not usable as a file name.
        FileNotFoundError
            If no set of this name is saved.
        OSError
            If the file cannot be deleted.
        """
        self._store.delete_class_set(name)
        self._changed()

    def import_archive(self, path: Path) -> None:
        """
        Copy a class set archive in as the set named after the file, replacing one of that name.

        It may run off the owning thread; follow it with ``announce_imported`` on the owning thread.

        Parameters
        ----------
        path : Path
            ``.ovirset`` file.

        Raises
        ------
        ValueError
            If the name is not usable or the file is not a valid class set archive.
        OSError
            If the file cannot be read or copied.
        """
        self._store.import_archive(path, path.stem)

    def announce_imported(self) -> None:
        """Tell the views that a set was imported."""
        self._changed()

    def _changed(self) -> None:
        self._notifier.changed(WorkspaceTopic.STATE, WorkspaceTopic.CLASS_SETS)
