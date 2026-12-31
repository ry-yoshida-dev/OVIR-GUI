import io
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.prompting import ReferenceImage
from ovir_gui.storage import ClassSet, ClassSetStore
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
WAIT_SECONDS = 30.0


class TestClassSetRoutes:
    """
    Class sets are written and read while the server answers other requests, and edits made meanwhile are not lost.
    """

    @pytest.fixture
    def client(self, tmp_path: Path) -> Iterator[TestClient]:
        availability: DeviceAvailability = DeviceAvailability(is_cuda_available=False, is_mps_available=False)
        application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), availability),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
            session=FakeRecognizerSession(),
        )
        with TestClient(application.build()) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            yield client

    @staticmethod
    def _names(client: TestClient) -> list[str]:
        return [entry["name"] for entry in client.get("/api/state").json()["classes"]]

    @staticmethod
    def _draft_body(client: TestClient, color: str) -> dict[str, object]:
        content: io.BytesIO = io.BytesIO()
        Image.new("RGB", (40, 30), color).save(content, "PNG")
        files: dict[str, tuple[str, bytes]] = {"file": (f"{color}.png", content.getvalue())}
        draft: Response = client.post("/api/references/drafts", files=files)
        return {"draft_id": draft.json()["draft_id"], "class_index": 0, "boxes": []}

    def _add_reference(self, client: TestClient, color: str) -> None:
        assert client.post("/api/references", json=self._draft_body(client, color)).is_success

    def test_reference_sent_twice_is_added_once(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        is_reading: threading.Event = threading.Event()
        may_finish: threading.Event = threading.Event()
        read: Callable[[str, Image.Image], ReferenceImage] = ReferenceImage.from_image

        def slow_read(name: str, image: Image.Image) -> ReferenceImage:
            is_reading.set()
            assert may_finish.wait(WAIT_SECONDS)
            return read(name, image)

        monkeypatch.setattr(ReferenceImage, "from_image", slow_read)
        body: dict[str, object] = self._draft_body(client, "red")
        with ThreadPoolExecutor(1) as executor:
            adding: Future[Response] = executor.submit(client.post, "/api/references", json=body)
            assert is_reading.wait(WAIT_SECONDS)
            releasing: threading.Timer = threading.Timer(1.0, may_finish.set)
            releasing.start()
            again: Response = client.post("/api/references", json=body)
            assert adding.result().is_success
        assert not again.is_success
        assert "no longer open" in again.text
        assert len(client.get("/api/state").json()["classes"][0]["references"]) == 1

    def test_reference_refused_can_be_sent_again(self, client: TestClient) -> None:
        body: dict[str, object] = self._draft_body(client, "red")
        assert not client.post("/api/references", json={**body, "class_index": 99}).is_success
        assert client.post("/api/references", json=body).is_success

    def test_saved_set_is_loaded_again_with_its_images(self, client: TestClient) -> None:
        self._add_reference(client, "red")
        self._add_reference(client, "blue")
        assert client.post("/api/class-sets/save", json={"name": "street"}).is_success
        state: dict[str, object] = client.get("/api/state").json()["class_set"]
        assert (state["name"], state["is_edited"], state["names"]) == ("street", False, ["street"])
        assert client.post("/api/classes/clear").is_success
        assert client.post("/api/class-sets/load", json={"name": "street"}).is_success
        classes: list[dict[str, list[dict[str, str]]]] = client.get("/api/state").json()["classes"]
        assert [reference["name"] for reference in classes[0]["references"]] == ["red.png", "blue.png"]
        image: Response = client.get(
            "/api/class-sets/street/image", params={"digest": classes[0]["references"][1]["digest"]}
        )
        assert Image.open(io.BytesIO(image.content)).convert("RGB").getpixel((5, 5)) == (0, 0, 254)

    def test_classes_edited_while_saving_stay_edited(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        is_writing: threading.Event = threading.Event()
        may_finish: threading.Event = threading.Event()
        write: object = ClassSetStore.write_class_set

        def slow_write(store: ClassSetStore, name: str, class_set: ClassSet) -> None:
            is_writing.set()
            assert may_finish.wait(WAIT_SECONDS)
            assert callable(write)
            write(store, name, class_set)

        monkeypatch.setattr(ClassSetStore, "write_class_set", slow_write)
        with ThreadPoolExecutor(1) as executor:
            saving: Future[Response] = executor.submit(client.post, "/api/class-sets/save", json={"name": "street"})
            assert is_writing.wait(WAIT_SECONDS)
            started: float = time.monotonic()
            assert client.put("/api/classes/text", json={"text": "tree"}).is_success
            assert time.monotonic() - started < WAIT_SECONDS / 2
            may_finish.set()
            assert saving.result().is_success
        state: dict[str, object] = client.get("/api/state").json()["class_set"]
        assert (state["name"], state["is_edited"]) == ("street", True)
        assert self._names(client) == ["tree"]

    def test_row_removed_twice_leaves_its_neighbors(self, client: TestClient) -> None:
        assert client.put("/api/classes/text", json={"text": "cat: kitten, tomcat\ndog\nbird"}).is_success
        kitten: dict[str, object] = {
            "class_names": [],
            "phrases": [{"class_name": "cat", "phrase": "kitten"}],
            "references": [],
        }
        dog: dict[str, object] = {"class_names": ["dog"], "phrases": [], "references": []}
        for body in (kitten, kitten, dog, dog):
            assert client.post("/api/classes/remove", json=body).is_success
        assert self._names(client) == ["cat", "bird"]
        assert client.get("/api/state").json()["classes"][0]["phrases"] == ["tomcat"]

    def test_class_list_file_replaces_the_classes(self, client: TestClient) -> None:
        files: dict[str, tuple[str, bytes]] = {"file": ("classes.txt", b"tree\nhouse: home, cabin\n")}
        assert client.post("/api/classes/file", files=files).is_success
        assert self._names(client) == ["tree", "house"]
        empty: Response = client.post("/api/classes/file", files={"file": ("empty.txt", b"\n")})
        assert empty.status_code == 400

    def test_exported_set_is_imported_under_its_file_name(self, client: TestClient) -> None:
        self._add_reference(client, "red")
        assert client.post("/api/class-sets/save", json={"name": "street"}).is_success
        content: bytes = client.get("/api/class-sets/street/file").content
        assert client.post("/api/class-sets/import", files={"file": ("copy.ovirset", content)}).is_success
        assert client.get("/api/state").json()["class_set"]["names"] == ["copy", "street"]
        assert client.post("/api/classes/file", files={"file": ("copy.ovirset", content)}).is_success
        assert client.get("/api/state").json()["class_set"]["name"] == ""
