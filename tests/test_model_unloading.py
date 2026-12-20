import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi import FastAPI
from fastapi.testclient import TestClient
from queued_task_scheduler import QueuedTaskScheduler
from recording_inference_listener import RecordingInferenceListener

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog, RecognitionModel
from ovir_gui.storage import ModelUnloadingStore
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import InferenceEngine, WorkspaceStores

ACCESS_TOKEN: str = "test-token"

IDLE_SECONDS: float = 0.05


class UnloadCountingSession(FakeRecognizerSession):
    """Fake session that tells whether a model is loaded and counts the unloads."""

    def __init__(self) -> None:
        super().__init__()
        self.is_holding_model: bool = True
        self.unloaded: threading.Event = threading.Event()
        self.unload_count: int = 0

    @property
    def loaded_model(self) -> RecognitionModel | None:
        """
        A stand-in for the loaded model while one is held.

        Returns
        -------
        RecognitionModel | None
            Any non-None value while held; ``None`` once unloaded.
        """
        return self if self.is_holding_model else None  # pyright: ignore[reportReturnType]  # type: ignore[return-value]

    def unload(self) -> None:
        """Forget the model and count the unload."""
        self.is_holding_model = False
        self.unload_count += 1
        self.unloaded.set()


class TestModelUnloading:
    """The worker unloads the model after the idle time only when one is set, and the choice is remembered."""

    @pytest.fixture(autouse=True)
    def engine(self) -> Iterator[None]:
        self.session: UnloadCountingSession = UnloadCountingSession()
        self.engine: InferenceEngine = InferenceEngine(
            QueuedTaskScheduler(), RecordingInferenceListener(), self.session
        )
        yield
        self.engine.stop()
        assert self.engine.join(10.0)

    def test_idle_model_is_unloaded_once(self) -> None:
        self.engine.unload_when_idle(IDLE_SECONDS)
        assert self.session.unloaded.wait(10.0)
        threading.Event().wait(IDLE_SECONDS * 4)
        assert self.session.unload_count == 1

    def test_model_stays_loaded_without_an_idle_time(self) -> None:
        self.engine.unload_when_idle(IDLE_SECONDS)
        self.engine.unload_when_idle(None)
        assert not self.session.unloaded.wait(IDLE_SECONDS * 4)
        assert self.session.is_holding_model

    def test_choice_is_remembered(self, tmp_path: Path) -> None:
        store: ModelUnloadingStore = ModelUnloadingStore(tmp_path)
        assert store.load() is None
        store.save(15)
        assert ModelUnloadingStore(tmp_path).load() == 15
        store.save(None)
        assert ModelUnloadingStore(tmp_path).load() is None
        _ = (tmp_path / ModelUnloadingStore.FILE_NAME).write_text("{broken", encoding="utf-8")
        assert ModelUnloadingStore(tmp_path).load() is None


class TestModelUnloadingRoute:
    """The state offers the choices, a chosen one is shown and kept for the next run, and others are refused."""

    @staticmethod
    def _client(data_directory: Path, root: Path) -> TestClient:
        application: FastAPI = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(data_directory),
            [root],
            root,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
        ).build()
        return TestClient(application)

    def test_choice_is_shown_kept_and_checked(self, tmp_path: Path) -> None:
        with self._client(tmp_path / "data", tmp_path) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            model: dict[str, object] = client.get("/api/state").json()["model"]
            assert model["idle_unload_minutes"] is None
            assert model["idle_unload_choices"] == [5, 15, 60]
            assert client.put("/api/model-unloading", json={"idle_minutes": 15}).status_code == 200
            assert client.get("/api/state").json()["model"]["idle_unload_minutes"] == 15
            assert client.put("/api/model-unloading", json={"idle_minutes": 7}).status_code == 400
        with self._client(tmp_path / "data", tmp_path) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            assert client.get("/api/state").json()["model"]["idle_unload_minutes"] == 15
