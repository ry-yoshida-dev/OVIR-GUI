from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from httpx import Response

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
PARENT_ORIGIN = "http://localhost:3000"
IMAGE_WIDTH = 64
IMAGE_HEIGHT = 48


class TestEmbeddingRoutes:
    """
    Embedding pages learn the allowed parent origins and get result documents, and every response limits framing to
    the embedding origins.
    """

    @pytest.fixture
    def image_path(self, tmp_path: Path) -> Path:
        path: Path = tmp_path / "field.png"
        _ = cv2.imwrite(str(path), np.zeros((IMAGE_HEIGHT, IMAGE_WIDTH, 3), dtype=np.uint8))
        return path

    @pytest.fixture
    def client(self, tmp_path: Path, image_path: Path) -> Iterator[TestClient]:
        availability: DeviceAvailability = DeviceAvailability(is_cuda_available=False, is_mps_available=False)
        application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), availability),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [image_path],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy.from_origins([PARENT_ORIGIN]),
        )
        with TestClient(application.build()) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            yield client

    def test_results_document_without_results_is_empty(self, client: TestClient, image_path: Path) -> None:
        response: Response = client.post("/api/results/document", json={"paths": [str(image_path)]})
        assert response.status_code == 200
        document: dict[str, object] = response.json()
        assert document["format"] == "ovir-gui-objects"
        assert document["pictures"] == []

    def test_document_of_a_closed_file_is_refused(self, client: TestClient, tmp_path: Path) -> None:
        response: Response = client.post("/api/results/document", json={"paths": [str(tmp_path / "missing.png")]})
        assert response.status_code == 400

    def test_responses_limit_framing_to_embedding_origins(self, client: TestClient) -> None:
        response: Response = client.get("/api/embedding")
        assert response.json() == {"parent_origins": [PARENT_ORIGIN]}
        assert response.headers["content-security-policy"] == f"frame-ancestors 'self' {PARENT_ORIGIN}"
        client.cookies.clear()
        refused: Response = client.get("/api/state")
        assert refused.status_code == 403
        assert refused.headers["content-security-policy"] == f"frame-ancestors 'self' {PARENT_ORIGIN}"

    def test_files_that_are_not_opened_are_told(self, client: TestClient, tmp_path: Path, image_path: Path) -> None:
        damaged: Path = tmp_path / "damaged.mp4"
        _ = damaged.write_bytes(b"not a video")
        notes: Path = tmp_path / "notes.txt"
        _ = notes.write_text("no picture", encoding="utf-8")
        unopened: list[str] = [str(tmp_path / "missing.png"), str(damaged), str(notes)]
        folder: Path = tmp_path / "empty"
        folder.mkdir()
        response: Response = client.post("/api/media/open", json={"paths": [str(image_path), str(folder), *unopened]})
        assert response.json() == {"unopened_paths": unopened}
