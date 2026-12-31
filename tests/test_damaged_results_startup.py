from pathlib import Path

from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image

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
    Damaged saved results keep neither the application from starting nor their files from being opened.
    """

    def test_damaged_archive_is_set_aside(self, tmp_path: Path) -> None:
        archive_path: Path = tmp_path / "data" / ResultsStore.EARLIER_FILE_NAME
        archive_path.parent.mkdir(parents=True)
        _ = archive_path.write_bytes(b"not a zip file")
        self._start(tmp_path)
        assert any(path.read_bytes() == b"not a zip file" for path in (tmp_path / "data").iterdir() if path.is_file())

    def test_damaged_part_is_moved_out_and_the_others_are_restored(self, tmp_path: Path) -> None:
        profile: ModelProfile = ModelProfile(RecognitionTask.DETECTION, "owlv2", "base", "weights", "cpu", "fp32", ())
        library: ResultLibrary = ResultLibrary()
        for name in ("first.png", "second.png"):
            Image.new("RGB", (24, 16)).save(tmp_path / name)
            library.record(
                profile,
                FrameKey(tmp_path / name),
                FrameResult(
                    task=RecognitionTask.DETECTION,
                    image_size=ImageSize(24, 16),
                    instances=(RecognizedInstance("car", "car", 0.8, PixelBox(3.0, 2.0, 9.0, 8.0), None),),
                ),
                PromptSignature(()),
                MediaStamp.from_path(tmp_path / name),
            )
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        part_path: Path = next(store.path.rglob("*.ovirresults"))
        _ = part_path.write_bytes(b"not a zip file")
        warning: str = self._start(tmp_path)
        [kept] = [path for path in (tmp_path / "data").iterdir() if path.name.startswith("results.unreadable")]
        assert (kept / part_path.relative_to(store.path)).read_bytes() == b"not a zip file"
        assert warning.startswith("1 damaged file of saved results could not be restored")
        assert kept.name in warning
        reloaded: ResultsStore = ResultsStore(tmp_path / "data")
        assert len(reloaded.load().catalog_of(profile).frame_keys) == 1
        assert reloaded.set_aside_parts is None

    @staticmethod
    def _start(tmp_path: Path) -> str:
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
            assert client.put("/api/inference", json={"mode": "all", "is_auto": False}).is_success
            for path in sorted(tmp_path.glob("*.png")):
                assert client.post("/api/media/open", json={"paths": [str(path)]}).is_success
            response: Response = client.get("/api/state")
            assert response.is_success
            return str(response.json()["warning"]["message"])
