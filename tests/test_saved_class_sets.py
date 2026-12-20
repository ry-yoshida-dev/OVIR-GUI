from pathlib import Path

import pytest

from ovir_gui.prompting import PicturePrompts
from ovir_gui.results import RecognitionTask
from ovir_gui.storage import ClassSet, ClassSetArchive
from ovir_gui.vocabulary import ClassDefinition
from ovir_gui.workspace import (
    ClassFile,
    ClassWorkbench,
    Notice,
    RecognitionSettings,
    SavedClassSets,
    StatusNotifier,
    WorkspaceStores,
    WorkspaceTopic,
)


class TopicRecorder:
    """Observer keeping the topics of every change."""

    def __init__(self) -> None:
        self.changes: list[frozenset[WorkspaceTopic]] = []

    def on_changed(self, topics: frozenset[WorkspaceTopic]) -> None:
        self.changes.append(topics)

    def on_notice(self, notice: Notice) -> None:
        pass


class TestSavedClassSets:
    """
    Saved class sets are written from, loaded into and renamed with the classes of a task, and every change of the
    saved sets is told to the views.
    """

    TASK: RecognitionTask = RecognitionTask.DETECTION

    @pytest.fixture(autouse=True)
    def saved_sets(self, tmp_path: Path) -> None:
        stores: WorkspaceStores = WorkspaceStores.in_directory(tmp_path / "data")
        self.settings: RecognitionSettings = RecognitionSettings(self.TASK)
        self.workbench: ClassWorkbench = ClassWorkbench(stores.class_set_store, self.settings, lambda _old, _new: None)
        self.workbench.restore(self.TASK, ClassSet((ClassDefinition.named("car"),)), PicturePrompts())
        notifier: StatusNotifier = StatusNotifier()
        self.recorder: TopicRecorder = TopicRecorder()
        notifier.add_observer(self.recorder)
        self.saved: SavedClassSets = SavedClassSets(stores.class_set_store, self.workbench, notifier)

    def _save(self, name: str) -> None:
        class_set: ClassSet = self.saved.classes_of(self.TASK)
        self.saved.write(name, class_set)
        self.saved.remember_saved(self.TASK, name, class_set)

    def test_saved_classes_are_tied_to_their_set(self) -> None:
        self._save("street")
        assert self.saved.names == ("street",)
        assert self.workbench.class_set_name == "street"
        assert not self.workbench.is_edited
        assert self.recorder.changes == [frozenset({WorkspaceTopic.STATE, WorkspaceTopic.CLASS_SETS})]

    def test_renamed_set_keeps_its_classes_tied(self) -> None:
        self._save("street")
        self.saved.rename("street", "road")
        assert self.saved.names == ("road",)
        assert self.workbench.class_set_name == "road"

    def test_loaded_set_replaces_the_classes(self) -> None:
        self._save("street")
        self.workbench.set_classes((ClassDefinition.named("dog"),))
        self.saved.read_edit("street")(self.workbench)
        assert self.workbench.class_names == ("car",)
        assert self.workbench.class_set_name == "street"

    def test_missing_set_has_no_file(self) -> None:
        with pytest.raises(KeyError, match="No class set named 'none'"):
            _ = self.saved.file_of("none")

    def test_deleted_and_imported_sets_are_told(self, tmp_path: Path) -> None:
        self._save("street")
        archive: Path = tmp_path / "copy.ovirset"
        _ = archive.write_bytes(self.saved.file_of("street").read_bytes())
        self.saved.delete("street")
        self.saved.import_archive(archive)
        self.saved.announce_imported()
        assert self.saved.names == ("copy",)
        assert len(self.recorder.changes) == 3


class TestClassFile:
    """A class set archive loads its classes into no saved set, any other file is read as a class list."""

    @pytest.fixture
    def workbench(self, tmp_path: Path) -> ClassWorkbench:
        stores: WorkspaceStores = WorkspaceStores.in_directory(tmp_path / "data")
        return ClassWorkbench(
            stores.class_set_store, RecognitionSettings(RecognitionTask.DETECTION), lambda _old, _new: None
        )

    def test_archive_is_loaded_as_a_class_set(self, tmp_path: Path, workbench: ClassWorkbench) -> None:
        path: Path = tmp_path / "animals.ovirset"
        ClassSetArchive(path).write(ClassSet((ClassDefinition.named("cat"), ClassDefinition.named("dog"))))
        ClassFile(path).read_edit()(workbench)
        assert workbench.class_names == ("cat", "dog")
        assert workbench.class_set_name == ""

    def test_other_files_are_read_as_class_lists(self, tmp_path: Path, workbench: ClassWorkbench) -> None:
        path: Path = tmp_path / "classes.txt"
        _ = path.write_text("car: car, suv\nperson\n", encoding="utf-8")
        ClassFile(path).read_edit()(workbench)
        assert workbench.class_names == ("car", "person")

    def test_empty_list_is_refused(self, tmp_path: Path, workbench: ClassWorkbench) -> None:
        path: Path = tmp_path / "empty.txt"
        _ = path.write_text("\n", encoding="utf-8")
        with pytest.raises(ValueError, match=r"No classes found in empty\.txt"):
            ClassFile(path).read_edit()(workbench)
