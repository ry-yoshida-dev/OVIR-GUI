from pathlib import Path

from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.storage import ResultsStore
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores


class TestDamagedResultsStartup:
    """
    A damaged results archive never keeps the application from starting.
    """

    def test_damaged_archive_is_set_aside(self, tmp_path: Path) -> None:
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.path.parent.mkdir(parents=True)
        _ = store.path.write_bytes(b"not a zip file")
        application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [],
            tmp_path,
            "test-token",
            "ovir_gui_test",
            EmbeddingPolicy(),
            FakeRecognizerSession(),
        )
        with TestClient(application.build()) as client:
            _ = client.get("/?token=test-token")
            assert client.get("/api/state").is_success
            assert any(path.read_bytes() == b"not a zip file" for path in store.path.parent.iterdir() if path.is_file())
