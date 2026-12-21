from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event

import pytest
from httpx2 import MockTransport, Request, Response
from huggingface_hub import constants
from huggingface_hub.errors import OfflineModeIsEnabled
from huggingface_hub.utils._http import hf_request_event_hook

from ovir_gui.inference.model_hub.client import HubClient
from ovir_gui.inference.model_hub.offline_switch import HubOfflineSwitch

HUB_URL = "https://huggingface.co/api/whoami-v2"
WAIT_SECONDS = 5.0
STILL_WAITING_SECONDS = 0.2


class TestHubOfflineSwitch:
    """A model loading offline does not make the account's requests on other threads fail, nor wait for them forever."""

    @pytest.fixture(autouse=True)
    def online(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(constants, "HF_HUB_OFFLINE", False)

    @pytest.fixture
    def client(self) -> Iterator[HubClient]:
        with HubClient(
            transport=MockTransport(lambda _request: Response(200, json={"name": "someone"})),
            event_hooks={"request": [hf_request_event_hook]},
        ) as client:
            yield client

    @pytest.fixture
    def executor(self) -> Iterator[ThreadPoolExecutor]:
        with ThreadPoolExecutor(max_workers=2) as executor:
            yield executor

    @staticmethod
    def _load_offline(loading: Event, loaded: Event) -> None:
        with HubOfflineSwitch.offline():
            loading.set()
            assert loaded.wait(WAIT_SECONDS)

    def test_the_offline_setting_is_restored(self) -> None:
        with HubOfflineSwitch.offline():
            assert constants.HF_HUB_OFFLINE
        assert not constants.HF_HUB_OFFLINE

    def test_a_waiting_request_is_sent_online_once_the_loading_ends(
        self, client: HubClient, executor: ThreadPoolExecutor
    ) -> None:
        loading, loaded = Event(), Event()
        loader: Future[None] = executor.submit(self._load_offline, loading, loaded)
        assert loading.wait(WAIT_SECONDS)

        def ask() -> int:
            with HubOfflineSwitch.online():
                return client.send(Request("GET", HUB_URL)).status_code

        answer: Future[int] = executor.submit(ask)
        with pytest.raises(TimeoutError):
            _ = answer.result(timeout=STILL_WAITING_SECONDS)
        loaded.set()
        loader.result(timeout=WAIT_SECONDS)
        assert answer.result(timeout=WAIT_SECONDS) == 200

    def test_the_user_setting_is_read_once_the_loading_ends(self, executor: ThreadPoolExecutor) -> None:
        loading, loaded = Event(), Event()
        loader: Future[None] = executor.submit(self._load_offline, loading, loaded)
        assert loading.wait(WAIT_SECONDS)
        setting: Future[bool] = executor.submit(HubOfflineSwitch.is_set_offline)
        loaded.set()
        loader.result(timeout=WAIT_SECONDS)
        assert not setting.result(timeout=WAIT_SECONDS)

    def test_a_request_of_the_loading_model_still_fails_at_once(
        self, client: HubClient, executor: ThreadPoolExecutor
    ) -> None:
        loading, loaded = Event(), Event()
        loader: Future[None] = executor.submit(self._load_offline, loading, loaded)
        assert loading.wait(WAIT_SECONDS)
        with pytest.raises(OfflineModeIsEnabled):
            _ = client.send(Request("GET", HUB_URL))
        loaded.set()
        loader.result(timeout=WAIT_SECONDS)
