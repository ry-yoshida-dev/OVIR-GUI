from pathlib import Path

from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient

from ovir_gui.data_types import ImageSize
from ovir_gui.inference import DeviceAvailability, ModelProfile, ModelSelector, PresetCatalog
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptSignature
from ovir_gui.result_library import ResultLibrary
from ovir_gui.results import FrameResult, PixelBox, RecognitionTask, RecognizedInstance
from ovir_gui.storage import ResultsStore
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores


class TestDamagedResultsStartup:
    """
    Damaged saved results never keep the application from starting.
    """

    def test_damaged_archive_is_set_aside(self, tmp_path: Path) -> None:
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.earlier_archive_path.parent.mkdir(parents=True)
        _ = store.earlier_archive_path.write_bytes(b"not a zip file")
        self._start(tmp_path)
        assert any(path.read_bytes() == b"not a zip file" for path in (tmp_path / "data").iterdir() if path.is_file())

    def test_damaged_part_sets_the_folder_aside(self, tmp_path: Path) -> None:
        profile: ModelProfile = ModelProfile(RecognitionTask.DETECTION, "owlv2", "base", "weights", "cpu", "fp32", ())
        library: ResultLibrary = ResultLibrary()
        library.record(
            profile,
            FrameKey(tmp_path / "missing.png"),
            FrameResult(
                task=RecognitionTask.DETECTION,
                image_size=ImageSize(24, 16),
                instances=(RecognizedInstance("car", "car", 0.8, PixelBox(3.0, 2.0, 9.0, 8.0), None),),
            ),
            PromptSignature(()),
            MediaStamp(mtime_ns=1, size=2),
        )
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        part_path: Path = next(store.path.rglob("*.ovirresults"))
        _ = part_path.write_bytes(b"not a zip file")
        self._start(tmp_path)
        kept: list[Path] = [
            path for path in (tmp_path / "data").iterdir() if path.name.startswith("results.unreadable")
        ]
        assert len(kept) == 1
        assert (kept[0] / part_path.relative_to(store.path)).read_bytes() == b"not a zip file"

    @staticmethod
    def _start(tmp_path: Path) -> None:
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
