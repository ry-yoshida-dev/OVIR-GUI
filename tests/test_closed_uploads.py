import time
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
TIMEOUT_SECONDS = 30.0

JsonDict = dict[str, object]


class TestClosedUploads:
    """
    Uploads no task has open are counted and deleted with their results, while open ones stay.
    """

    @pytest.fixture
    def client(self, tmp_path: Path) -> Iterator[TestClient]:
        application: FastAPI = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
            FakeRecognizerSession(),
        ).build()
        with TestClient(application) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            yield client

    def test_nothing_is_closed_without_uploads(self, client: TestClient) -> None:
        assert client.get("/api/uploads/closed").json() == {
            "file_count": 0,
            "size_bytes": 0,
            "is_closing_undoable": False,
        }

    def test_open_uploads_are_kept(self, client: TestClient, tmp_path: Path) -> None:
        self._upload(client, "first.png", 40)
        assert client.get("/api/uploads/closed").json()["file_count"] == 0
        assert client.post("/api/uploads/closed/delete").is_success
        assert self._uploaded(tmp_path, "first.png").is_file()

    def test_closed_upload_is_deleted_with_its_results(self, client: TestClient, tmp_path: Path) -> None:
        assert client.put("/api/inference", json={"mode": "all", "is_auto": True}).is_success
        self._upload(client, "first.png", 40)
        self._upload(client, "second.png", 90)
        self._wait_idle(client)
        first: Path = self._uploaded(tmp_path, "first.png")
        assert self._recognized_count(client) == 2
        assert client.post("/api/media/close", json={"paths": [str(first)]}).is_success
        assert client.get("/api/uploads/closed").json() == {
            "file_count": 1,
            "size_bytes": first.stat().st_size,
            "is_closing_undoable": True,
        }
        assert client.post("/api/uploads/closed/delete").is_success
        assert not first.exists()
        assert self._uploaded(tmp_path, "second.png").is_file()
        assert self._recognized_count(client) == 1
        assert client.get("/api/uploads/closed").json()["file_count"] == 0
        assert client.post("/api/media/undo").status_code == 400

    def test_closed_upload_of_a_folder_leaves_no_empty_folder(self, client: TestClient, tmp_path: Path) -> None:
        self._upload(client, "folder/inner.png", 40)
        inner: Path = self._uploaded(tmp_path, "folder/inner.png")
        assert client.post("/api/media/close", json={"paths": [str(inner)]}).is_success
        assert client.post("/api/uploads/closed/delete").is_success
        assert not inner.parent.exists()
        assert (tmp_path / "data" / "uploads").is_dir()

    @staticmethod
    def _upload(client: TestClient, name: str, shade: int) -> None:
        encoded: bytes = cv2.imencode(".png", np.full((48, 64, 3), shade, dtype=np.uint8))[1].tobytes()
        assert client.post("/api/uploads", files=[("files", (name, encoded, "image/png"))]).is_success

    @staticmethod
    def _uploaded(tmp_path: Path, name: str) -> Path:
        return (tmp_path / "data" / "uploads" / name).resolve()

    def _recognized_count(self, client: TestClient) -> int:
        profiles: object = self._state(client)["profiles"]
        assert isinstance(profiles, list)
        return sum(int(profile["recognized_frame_count"]) for profile in profiles if isinstance(profile, dict))

    def _wait_idle(self, client: TestClient) -> None:
        deadline: float = time.monotonic() + TIMEOUT_SECONDS
        while True:
            state: JsonDict = self._state(client)
            if not state["is_busy"] and state["background_progress"] is None and not state["activity"]:
                return
            assert time.monotonic() < deadline, "inference did not finish"
            time.sleep(0.05)

    @staticmethod
    def _state(client: TestClient) -> JsonDict:
        state: object = client.get("/api/state").json()
        assert isinstance(state, dict)
        return {str(key): value for key, value in state.items()}
