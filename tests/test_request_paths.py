import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
IDLE_TIMEOUT_SECONDS = 30.0


class TestRequestPaths:
    """
    A file is found by the path it was opened with, and result documents cover the files asked for.
    """

    @pytest.fixture
    def linked_path(self, tmp_path: Path) -> Path:
        folder: Path = tmp_path / "photos"
        folder.mkdir()
        Image.new("RGB", (64, 48)).save(folder / "field.png")
        link: Path = tmp_path / "link"
        try:
            link.symlink_to(folder, target_is_directory=True)
        except OSError:
            pytest.skip("This system does not let the user create symbolic links.")
        return link / "field.png"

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
        with TestClient(application.build(), raise_server_exceptions=False) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            yield client

    def _open(self, client: TestClient, path: Path) -> None:
        assert client.post("/api/media/open", json={"paths": [str(path)]}).is_success
        deadline: float = time.monotonic() + IDLE_TIMEOUT_SECONDS
        while not client.get("/api/results").json()["pictures"] and time.monotonic() < deadline:
            time.sleep(0.05)

    def test_file_opened_through_a_link_is_shown_described_and_closed(
        self, client: TestClient, linked_path: Path
    ) -> None:
        self._open(client, linked_path)
        assert client.post("/api/media/show", json={"path": str(linked_path)}).status_code == 200
        described: Response = client.post("/api/results/document", json={"paths": [str(linked_path)]})
        assert [picture["path"] for picture in described.json()["pictures"]] == [str(linked_path.resolve())]
        assert client.post("/api/media/close", json={"paths": [str(linked_path)]}).is_success
        assert client.get("/api/state").json()["media"] == []

    def test_document_of_no_file_is_empty_and_of_null_holds_every_file(
        self, client: TestClient, linked_path: Path
    ) -> None:
        self._open(client, linked_path)
        assert client.post("/api/results/document", json={"paths": []}).json()["pictures"] == []
        assert len(client.post("/api/results/document", json={"paths": None}).json()["pictures"]) == 1

    def test_document_of_thousands_of_files_is_answered(self, client: TestClient, linked_path: Path) -> None:
        self._open(client, linked_path)
        response: Response = client.post("/api/results/document", json={"paths": [str(linked_path)] * 5000})
        assert response.status_code == 200

    def test_home_of_an_unknown_user_is_a_client_error(self, client: TestClient) -> None:
        unknown: str = "~nobody-of-this-name/photos"
        assert client.get("/api/files", params={"path": unknown}).status_code == 400
        assert client.get("/api/export/folder", params={"path": unknown}).status_code == 400
        assert client.post("/api/media/open", json={"paths": [unknown]}).status_code == 400
        assert client.post("/api/references/drafts/path", json={"path": unknown}).status_code == 400
