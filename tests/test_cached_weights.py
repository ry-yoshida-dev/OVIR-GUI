import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic
from typing import cast
from unittest.mock import MagicMock

import pytest
from huggingface_hub import constants

from ovir_gui.inference import (
    ModelHubAccount,
    RecognitionModel,
    RecognizerSession,
    WeightsAccess,
    WeightsAccessError,
    WeightsStorage,
)

REPOSITORY: str = "owner/gated"
COMMIT_HASH: str = "0123456789abcdef0123456789abcdef01234567"
COMPLETE_FILES: dict[str, str] = {
    "config.json": "{}",
    "processor_config.json": "{}",
    "tokenizer_config.json": "{}",
    "tokenizer.json": "{}",
    "model.safetensors": "weights",
}


def cache_files(hub_cache: Path, files: dict[str, str]) -> None:
    repository: Path = hub_cache / ("models--" + REPOSITORY.replace("/", "--"))
    snapshot: Path = repository / "snapshots" / COMMIT_HASH
    snapshot.mkdir(parents=True)
    (repository / "refs").mkdir()
    _ = (repository / "refs" / "main").write_text(COMMIT_HASH)
    for name, content in files.items():
        _ = (snapshot / name).write_text(content)


class RefusingHandler(BaseHTTPRequestHandler):
    """
    Hub refusing every request of an account that is not logged in.
    """

    def do_GET(self) -> None:
        self.send_response(401)
        self.send_header("X-Error-Code", "GatedRepo")
        self.send_header("Content-Length", "0")
        self.end_headers()


class SilentHandler(BaseHTTPRequestHandler):
    """
    Hub accepting connections without ever answering.
    """

    released: threading.Event = threading.Event()

    def do_GET(self) -> None:
        _ = self.released.wait(30.0)


def serve(handler: type[BaseHTTPRequestHandler]) -> ThreadingHTTPServer:
    server: ThreadingHTTPServer = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class TestCachedWeights:
    """
    Weights completely on this computer load although the hub refuses the account, a part of them does not, and a hub
    that never answers does not block.
    """

    @pytest.fixture
    def hub_cache(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        directory: Path = tmp_path / "hub"
        monkeypatch.setattr("ovir_gui.inference.weights.storage.HF_HUB_CACHE", str(directory))
        monkeypatch.setattr("ovir_gui.inference.model_hub.account.get_token", lambda: None)
        monkeypatch.setattr(constants, "HF_HUB_OFFLINE", False)
        return directory

    @pytest.fixture
    def refusing_account(self, hub_cache: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModelHubAccount]:
        server: ThreadingHTTPServer = serve(RefusingHandler)
        account: ModelHubAccount = ModelHubAccount()
        monkeypatch.setattr(account._api, "endpoint", f"http://127.0.0.1:{server.server_port}")
        yield account
        server.shutdown()

    @staticmethod
    def _model(offline_states: list[bool]) -> RecognitionModel:
        model: MagicMock = MagicMock(spec=RecognitionModel)
        model.downloaded_weights_paths = (REPOSITORY,)
        model.build_recognizer.side_effect = lambda: offline_states.append(constants.HF_HUB_OFFLINE)
        return cast(RecognitionModel, model)

    def test_complete_weights_load_offline_when_the_hub_refuses(
        self, hub_cache: Path, refusing_account: ModelHubAccount
    ) -> None:
        cache_files(hub_cache, COMPLETE_FILES)
        offline_states: list[bool] = []
        RecognizerSession(refusing_account).load(self._model(offline_states))
        assert offline_states == [True]
        assert not constants.HF_HUB_OFFLINE
        assert refusing_account.access_to(REPOSITORY) is WeightsAccess.LOGIN_NEEDED
        assert refusing_account.access_to_weights(REPOSITORY) is WeightsAccess.GRANTED

    @pytest.mark.parametrize("missing_name", [name for name in COMPLETE_FILES if name != "tokenizer_config.json"])
    def test_weights_downloaded_in_part_need_access(
        self, hub_cache: Path, refusing_account: ModelHubAccount, missing_name: str
    ) -> None:
        cache_files(hub_cache, {name: text for name, text in COMPLETE_FILES.items() if name != missing_name})
        with pytest.raises(WeightsAccessError):
            RecognizerSession(refusing_account).load(self._model([]))

    @pytest.mark.parametrize(("stored_shards", "is_complete"), [((), False), (("a",), False), (("a", "b"), True)])
    def test_sharded_weights_need_every_shard(
        self, hub_cache: Path, stored_shards: tuple[str, ...], is_complete: bool
    ) -> None:
        files: dict[str, str] = {name: text for name, text in COMPLETE_FILES.items() if name != "model.safetensors"}
        files["model.safetensors.index.json"] = json.dumps({"weight_map": {"first": "a", "second": "b"}})
        cache_files(hub_cache, files | dict.fromkeys(stored_shards, "weights"))
        assert WeightsStorage(hub_cache, []).is_complete(REPOSITORY) is is_complete

    def test_a_hub_that_never_answers_is_given_up(self, hub_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        server: ThreadingHTTPServer = serve(SilentHandler)
        monkeypatch.setattr(ModelHubAccount, "REQUEST_TIMEOUT_SECONDS", 0.2)
        account: ModelHubAccount = ModelHubAccount()
        monkeypatch.setattr(account._api, "endpoint", f"http://127.0.0.1:{server.server_port}")
        started_at: float = monotonic()
        assert account.access_to(REPOSITORY) is WeightsAccess.UNKNOWN
        assert monotonic() - started_at < 5.0
        SilentHandler.released.set()
        server.shutdown()

    @pytest.mark.parametrize("variable", ["", "configured"])
    def test_ultralytics_settings_are_read_where_ultralytics_writes_them(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, variable: str
    ) -> None:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr("sys.platform", "linux")
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "default"))
        monkeypatch.setenv("YOLO_CONFIG_DIR", "" if variable == "" else str(tmp_path / variable))
        weights_directory: Path = tmp_path / "weights"
        weights_directory.mkdir()
        _ = (weights_directory / "yoloe.pt").write_bytes(b"weights")
        settings: Path = tmp_path / (variable or "default") / "Ultralytics" / "settings.json"
        settings.parent.mkdir(parents=True)
        _ = settings.write_text(json.dumps({"weights_dir": str(weights_directory)}))
        assert [stored.weights_path for stored in WeightsStorage.on_this_computer().stored(["yoloe.pt"])] == [
            "yoloe.pt"
        ]
