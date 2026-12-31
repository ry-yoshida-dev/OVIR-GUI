from collections.abc import Callable, Iterator
from io import BytesIO
from pathlib import Path

import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient
from PIL import Image

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.media import FrameKey
from ovir_gui.prompting import ExemplarBox, ObjectMark, PicturePrompts, ReferenceBox, ReferenceImage
from ovir_gui.results import RecognitionTask
from ovir_gui.storage import ClassSet
from ovir_gui.vocabulary import ClassDefinition
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import ClassWorkbench, RecognitionSettings, WorkspaceStores


class TestClassUndo:
    """
    Every edit of the classes is undone and redone with the reference images, drawings, review settings and class set
    that went with it, for the task it was made in.
    """

    TASK: RecognitionTask = RecognitionTask.DETECTION
    KEY: FrameKey = FrameKey(Path("/media/street.png"))

    @pytest.fixture(autouse=True)
    def bench_with_classes(self, tmp_path: Path) -> None:
        self.settings: RecognitionSettings = RecognitionSettings(self.TASK)
        self.renamings: list[tuple[str, str]] = []
        self.stores: WorkspaceStores = WorkspaceStores.in_directory(tmp_path / "data")
        self.bench: ClassWorkbench = ClassWorkbench(
            self.stores.class_set_store,
            self.settings,
            lambda old, new: self.renamings.append((old.name, new.name)),
        )
        classes: tuple[ClassDefinition, ...] = tuple(
            ClassDefinition.parse(line) for line in ("car: car, sedan", "bus", "person")
        )
        self.bench.restore(self.TASK, ClassSet(classes), PicturePrompts())

    def _reference(self, class_name: str, color: str) -> ReferenceImage:
        image: Image.Image = Image.new("RGB", (40, 30), color)
        reference: ReferenceImage = ReferenceImage.from_image(f"{color}.png", image)
        self.bench.add_reference_boxes([ReferenceBox(reference, class_name, 1.0, 2.0, 30.0, 20.0)], image)
        return reference

    def _draw(self, class_name: str, object_id: int) -> None:
        board = self.bench.picture_board
        board.edit(self.KEY.path, lambda it: it.add_exemplar(ExemplarBox(self.KEY, class_name, 0.0, 0.0, 5.0, 5.0)))
        mark: ObjectMark = ObjectMark(self.KEY, object_id, class_name, box=(0.0, 0.0, 5.0, 5.0))
        board.edit(self.KEY.path, lambda it: it.set_mark(mark))

    def test_removed_reference_image_returns_in_place(self) -> None:
        red: ReferenceImage = self._reference("car", "red")
        _ = self._reference("car", "blue")
        before: ClassSet = self.bench.class_set_of(self.TASK)
        self.bench.remove((), (), [("car", red)])
        assert self.bench.undo_description == "removing the image 'red.png' from 'car'"
        self.bench.undo()
        assert self.bench.class_set_of(self.TASK).has_same_classes(before)
        assert self.bench.reference_board.pixels_of(red).size == (40, 30)
        self.bench.redo()
        assert red not in self.bench.reference_board.reference_images
        assert self.bench.redo_description is None

    @pytest.mark.parametrize(
        ("edit", "description"),
        [
            (lambda bench: bench.add_class(1, "dog: dog, puppy"), "adding the class 'dog'"),
            (lambda bench: bench.add_phrases(0, 1, "suv"), "adding the prompt 'suv' to 'car'"),
            (lambda bench: bench.add_phrases(0, 1, "suv, van"), "adding 2 prompts to 'car'"),
            (lambda bench: bench.rename_class(0, "vehicle"), "renaming the class 'car' to 'vehicle'"),
            (lambda bench: bench.rename_phrase(0, 1, "van"), "changing the prompt 'sedan' to 'van'"),
            (lambda bench: bench.remove((), [("car", "sedan")], ()), "removing the prompt 'sedan' from 'car'"),
            (lambda bench: bench.remove(("car", "bus"), (), ()), "removing 2 entries"),
            (lambda bench: bench.move_phrase(0, 1, 1, 0), "moving the prompt 'sedan' to 'bus'"),
            (lambda bench: bench.move_phrase(0, 1, 0, 0), "moving the prompt 'sedan'"),
            (lambda bench: bench.promote_phrase(0, 1, 0), "making the prompt 'sedan' a class"),
            (lambda bench: bench.set_classes(()), "clearing the classes"),
            (lambda bench: bench.set_classes((ClassDefinition.named("dog"),)), "editing the classes as text"),
            (lambda bench: bench.apply_class_list((ClassDefinition.named("dog"),), "a.txt"), "loading 'a.txt'"),
        ],
    )
    def test_every_edit_is_undone_and_redone(self, edit: Callable[[ClassWorkbench], object], description: str) -> None:
        before: tuple[ClassDefinition, ...] = self.bench.classes
        edit(self.bench)
        after: tuple[ClassDefinition, ...] = self.bench.classes
        assert after != before
        assert self.bench.undo_description == description
        self.bench.undo()
        assert self.bench.classes == before
        assert not self.bench.is_edited
        self.bench.redo()
        assert self.bench.classes == after

    def test_removed_class_returns_with_its_drawings_beside_those_drawn_since(self) -> None:
        self._draw("car", 1)
        self.bench.remove(("car",), (), ())
        assert not self.bench.picture_board.prompts.marks
        self._draw("bus", 1)
        self.bench.undo()
        prompts: PicturePrompts = self.bench.picture_board.prompts
        assert {(mark.class_name, mark.object_id) for mark in prompts.marks} == {("bus", 1), ("car", 2)}
        assert {box.class_name for box in prompts.exemplars} == {"bus", "car"}
        # Stepping back the drawings must not drop those that returned.
        assert not self.bench.picture_board.can_undo(self.KEY.path)
        self.bench.redo()
        assert {mark.class_name for mark in self.bench.picture_board.prompts.marks} == {"bus"}

    def test_drawings_on_an_added_class_return_when_it_is_redone(self) -> None:
        _ = self.bench.add_class(0, "dog")
        self._draw("dog", 1)
        self.bench.undo()
        assert not self.bench.picture_board.prompts.marks
        self.bench.redo()
        assert [mark.class_name for mark in self.bench.picture_board.prompts.marks] == ["dog"]

    def test_undone_renaming_is_followed_by_drawings_and_review_settings(self) -> None:
        self._draw("car", 1)
        self.bench.rename_class(0, "vehicle")
        self.bench.undo()
        assert [mark.class_name for mark in self.bench.picture_board.prompts.marks] == ["car"]
        assert self.renamings == [("car", "vehicle"), ("vehicle", "car")]
        self.bench.redo()
        assert [mark.class_name for mark in self.bench.picture_board.prompts.marks] == ["vehicle"]
        assert self.renamings[-1] == ("car", "vehicle")

    def test_failed_and_empty_edits_are_not_remembered(self) -> None:
        with pytest.raises(ValueError, match="already exists"):
            _ = self.bench.add_class(0, "car")
        self.bench.remove(("gone",), (), ())
        assert self.bench.undo_description is None
        with pytest.raises(IndexError):
            self.bench.undo()

    def test_each_task_keeps_its_own_steps(self) -> None:
        _ = self.bench.add_class(0, "dog")
        self.settings.task = RecognitionTask.CLASSIFICATION
        assert self.bench.undo_description is None
        self.settings.task = self.TASK
        self.bench.undo()
        assert self.bench.class_names == ("car", "bus", "person")

    def _save(self, name: str) -> None:
        class_set: ClassSet = self.bench.class_set_of(self.TASK)
        self.stores.class_set_store.write_class_set(name, class_set)
        self.bench.remember_saved(self.TASK, name, class_set)

    def test_undoing_past_a_save_tells_the_classes_differ_from_the_set(self) -> None:
        self._save("street")
        self.bench.remove(("car",), (), ())
        self.bench.undo()
        assert not self.bench.is_edited
        self.bench.redo()
        assert self.bench.is_edited
        self._save("street")
        self.bench.undo()
        assert self.bench.is_edited
        assert self.bench.is_unsaved
        self.bench.redo()
        assert not self.bench.is_edited

    def test_undoing_a_load_ties_the_classes_to_their_set_again(self) -> None:
        self._save("street")
        self.bench.apply_class_set(ClassSet((ClassDefinition.named("dog"),)), "animals.ovirset", "")
        self.stores.class_set_store.rename_class_set("street", "road")
        self.bench.follow_renamed_class_set("street", "road")
        self.bench.undo()
        assert self.bench.class_set_name == "road"
        assert not self.bench.is_edited


class TestClassUndoRoutes:
    """The page undoes and redoes the edits of the classes and is told what they were."""

    ACCESS_TOKEN: str = "test-token"

    @pytest.fixture
    def client(self, tmp_path: Path) -> Iterator[TestClient]:
        application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability(False, False)),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [],
            tmp_path,
            self.ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
            session=FakeRecognizerSession(),
        )
        with TestClient(application.build()) as client:
            _ = client.get(f"/?token={self.ACCESS_TOKEN}")
            yield client

    @staticmethod
    def _classes(client: TestClient) -> tuple[object, object]:
        state: dict[str, object] = client.get("/api/state").json()
        return state["classes"], state["class_history"]

    def test_removed_reference_image_is_brought_back(self, client: TestClient) -> None:
        assert client.put("/api/classes/text", json={"text": "car"}).is_success
        encoded: BytesIO = BytesIO()
        Image.new("RGB", (40, 30), "red").save(encoded, "PNG")
        draft: dict[str, object] = client.post(
            "/api/references/drafts", files={"file": ("red.png", encoded.getvalue())}
        ).json()
        body: dict[str, object] = {"draft_id": draft["draft_id"], "class_index": 0, "boxes": [[1, 2, 30, 20]]}
        assert client.post("/api/references", json=body).is_success
        before, _ = self._classes(client)
        assert isinstance(before, list)
        reference: dict[str, object] = before[0]["references"][0]
        removed: dict[str, object] = {"class_name": "car", "name": reference["name"], "digest": reference["digest"]}
        removal: dict[str, object] = {"class_names": [], "phrases": [], "references": [removed]}
        assert client.post("/api/classes/remove", json=removal).is_success
        assert client.post("/api/classes/undo").is_success
        assert self._classes(client) == (
            before,
            {"undo": "adding the image 'red.png' to 'car'", "redo": "removing the image 'red.png' from 'car'"},
        )
        assert client.post("/api/classes/redo").is_success
        assert client.post("/api/classes/redo").status_code == 400
