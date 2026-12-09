import time
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import cv2
import numpy as np
import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient

from ovir_gui.inference import (
    DeviceAvailability,
    ModelSelector,
    PresetCatalog,
    RecognitionModel,
    RecognitionOutcome,
    WeightsAccess,
    WeightsAccessError,
)
from ovir_gui.media import KeyedPicture
from ovir_gui.prompting import LabeledPrompt
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
TIMEOUT_SECONDS = 30.0
JsonDict = dict[str, object]


class GatedRecognizerSession(FakeRecognizerSession):
    """
    Fake session refusing to load any model, as a Hugging Face account without access would, until it is unlocked;
    counts the refused attempts.
    """

    def __init__(self) -> None:
        super().__init__()
        self.is_locked: bool = True
        self.refused_count: int = 0

    def recognize(
        self, model: RecognitionModel, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt
    ) -> RecognitionOutcome:
        if self.is_locked:
            self.refused_count += 1
            raise WeightsAccessError(model.weights_path, WeightsAccess.LOGIN_NEEDED)
        return super().recognize(model, pictures, prompt)


class TestWeightsAccessWait:
    """
    Recognition whose model needs a Hugging Face login stops without an error and asks to log in; once logged in, the
    job the user asked for runs again, and a declined login is not asked again until the user runs or retries.
    """

    @pytest.fixture
    def session(self) -> GatedRecognizerSession:
        return GatedRecognizerSession()

    @pytest.fixture
    def client(self, tmp_path: Path, session: GatedRecognizerSession) -> Iterator[TestClient]:
        media_directory: Path = tmp_path / "media"
        media_directory.mkdir()
        for index in range(3):
            _ = cv2.imwrite(str(media_directory / f"{index}.png"), np.full((32, 48, 3), index * 60, dtype=np.uint8))
        application = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [media_directory],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
            session,
        ).build()
        with TestClient(application) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            assert client.put("/api/inference", json={"mode": "all", "is_auto": False}).is_success
            self._wait_until(client, lambda state: len(self._list(state, "media")) == 3)
            yield client

    def test_run_waits_for_a_login_without_an_error(self, client: TestClient, session: GatedRecognizerSession) -> None:
        assert client.post("/api/run", json={"is_skipping_approved": True}).is_success
        state: JsonDict = self._wait_until(client, lambda state: self._access_repository(state) is not None)
        assert "failed" not in str(self._dict(state, "status")["message"])
        assert session.recognized_count == 0

    def test_login_runs_the_job_again(self, client: TestClient, session: GatedRecognizerSession) -> None:
        assert client.post("/api/run", json={"is_skipping_approved": True}).is_success
        _ = self._wait_until(client, lambda state: self._access_repository(state) is not None)
        session.is_locked = False
        assert client.post("/api/model-hub/recognition/resume").is_success
        state: JsonDict = self._wait_until(client, lambda state: session.recognized_count > 0 and not state["is_busy"])
        assert self._access_repository(state) is None

    def test_declined_login_is_not_asked_again_until_the_user_runs(
        self, client: TestClient, session: GatedRecognizerSession
    ) -> None:
        assert client.put("/api/inference", json={"mode": "all", "is_auto": True}).is_success
        _ = self._wait_until(client, lambda state: self._access_repository(state) is not None)
        assert client.post("/api/model-hub/recognition/decline").is_success
        refused_count: int = session.refused_count
        assert client.put("/api/inference", json={"mode": "all", "is_auto": True}).is_success
        state: JsonDict = self._state(client)
        assert self._access_repository(state) is None
        assert self._dict(state, "inference")["pause_reason"] is not None
        assert session.refused_count == refused_count
        assert client.post("/api/run", json={"is_skipping_approved": True}).is_success
        _ = self._wait_until(client, lambda state: self._access_repository(state) is not None)

    def _wait_until(self, client: TestClient, is_reached: Callable[[JsonDict], bool]) -> JsonDict:
        deadline: float = time.monotonic() + TIMEOUT_SECONDS
        while True:
            state: JsonDict = self._state(client)
            if is_reached(state):
                return state
            assert time.monotonic() < deadline, "the state was not reached"
            time.sleep(0.05)

    @staticmethod
    def _state(client: TestClient) -> JsonDict:
        state: object = client.get("/api/state").json()
        assert isinstance(state, dict)
        return {str(key): value for key, value in state.items()}

    @staticmethod
    def _dict(state: JsonDict, key: str) -> JsonDict:
        value: object = state[key]
        assert isinstance(value, dict)
        return {str(entry): item for entry, item in value.items()}

    @staticmethod
    def _list(state: JsonDict, key: str) -> list[object]:
        value: object = state[key]
        assert isinstance(value, list)
        return list(value)

    def _access_repository(self, state: JsonDict) -> object:
        return self._dict(state, "inference")["access_repository"]
