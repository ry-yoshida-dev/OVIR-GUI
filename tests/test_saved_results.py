import hashlib
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import cv2
import numpy as np
import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient
from httpx2 import Response
from manual_task_scheduler import ManualTaskScheduler

from ovir_gui.data_types import ImageSize
from ovir_gui.inference import DeviceAvailability, ModelProfile, ModelSelector, PresetCatalog
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptSignature
from ovir_gui.result_library import ResultCatalog, ResultLibrary, StoredResult
from ovir_gui.results import FrameResult, PixelBox, RecognitionTask, RecognizedInstance
from ovir_gui.storage import RestoredMedia, ResultsSnapshot, ResultsStore
from ovir_gui.storage.files.zip_manifest import ZipManifest
from ovir_gui.storage.results.folder import ResultsFolder
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import StatusNotifier, WorkspaceStores
from ovir_gui.workspace.saved_results import SavedResults
from ovir_gui.workspace.scheduling.deferred_saver import DeferredSaver

ACCESS_TOKEN = "test-token"


class TestSavedResults:
    """
    Saved results are read when their file is opened, those of other files stay on disk untouched, and those of files
    that no longer exist are deleted once the user confirmed them.
    """

    @pytest.fixture(autouse=True)
    def saved(self, tmp_path: Path) -> None:
        self.data_directory: Path = tmp_path / "data"
        self.folder: Path = tmp_path / "media"
        self.folder.mkdir()
        self.profile: ModelProfile = ModelProfile(
            RecognitionTask.DETECTION, "owlv2", "base", "weights", "cpu", "fp32", ()
        )
        self.names: tuple[str, ...] = ("a.png", "b.png", "c.png")
        library: ResultLibrary = ResultLibrary()
        for name in self.names:
            assert cv2.imwrite(str(self.folder / name), np.zeros((16, 24, 3), dtype=np.uint8))
            self._record(library, name)
        library.catalog_of(self.profile).set_accepted(self._key("a.png"), [0], False)
        store: ResultsStore = ResultsStore(self.data_directory)
        store.write(store.snapshot(library))

    def _key(self, name: str) -> FrameKey:
        return FrameKey(self.folder / name)

    def _record(self, library: ResultLibrary, name: str, class_name: str = "car") -> None:
        library.record(
            self.profile,
            self._key(name),
            FrameResult(
                task=RecognitionTask.DETECTION,
                image_size=ImageSize(24, 16),
                instances=(RecognizedInstance(class_name, class_name, 0.8, PixelBox(3.0, 2.0, 9.0, 8.0), None),),
            ),
            PromptSignature(()),
            MediaStamp.from_path(self.folder / name),
        )

    def _saved_names(self) -> set[str]:
        library: ResultLibrary = ResultsStore(self.data_directory).load()
        return {key.path.name for profile in library.profiles for key in library.catalog_of(profile).frame_keys}

    def test_results_are_read_as_their_files_are_opened(self) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        assert library.profiles == (self.profile,)
        assert len(library.catalog_of(self.profile)) == 0
        restored: RestoredMedia = store.read_media([self.folder / "a.png", self.folder / "new.png"])
        [(frame_key, stored)] = restored.pictures[self.profile]
        assert frame_key == self._key("a.png")
        assert stored.rejected_indices == frozenset({0})

    def test_results_of_files_not_opened_survive_saves(self) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        library.restore(self.profile, store.read_media([self.folder / "a.png"]).pictures[self.profile])
        # Read but never added, as when the task changes before the file is opened.
        _ = store.read_media([self.folder / "b.png"])
        self._record(library, "a.png", "dog")
        store.write(store.snapshot(library))
        assert self._saved_names() == set(self.names)
        assert library.catalog_of(self.profile).remove_media(self.folder / "a.png")
        store.write(store.snapshot(library))
        assert self._saved_names() == {"b.png", "c.png"}

    def test_removed_profile_does_not_come_back_with_new_results(self) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        library.remove(self.profile)
        store.forget_profiles([self.profile])
        self._record(library, "c.png")
        assert store.read_media([self.folder / "a.png"]).pictures == {}
        store.write(store.snapshot(library))
        assert self._saved_names() == {"c.png"}

    def test_forgotten_files_lose_their_results(self) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        store.forget_media([self.folder / "a.png"])
        store.write(store.snapshot(library))
        assert self._saved_names() == {"b.png", "c.png"}

    def test_opened_file_shows_its_results_and_keeps_the_others(self) -> None:
        with self._client() as client:
            self._open(client, "a.png")
            assert self._finding_acceptance(client) == {"a.png": [False]}
            self._open(client, "b.png")
            assert self._finding_acceptance(client) == {"a.png": [False], "b.png": [True]}
        assert self._saved_names() == set(self.names)

    def test_results_of_missing_files_are_deleted_once_confirmed(self) -> None:
        with self._client() as client:
            self._open(client, "a.png")
            assert client.get("/api/results/missing").json()["file_count"] == 0
            for name in self.names:
                (self.folder / name).unlink()
            found: dict[str, object] = client.get("/api/results/missing").json()
            assert found["file_count"] == 2  # a.png is open
            assert found["folders"] == [str(self.folder)]
            assert found["folder_count"] == 1
            size: object = found["size_bytes"]
            assert isinstance(size, int) and size > 0
            assert cv2.imwrite(str(self.folder / "c.png"), np.zeros((16, 24, 3), dtype=np.uint8))
            body: dict[str, object] = {"serial": found["serial"]}
            assert client.post("/api/results/missing/delete", json=body).is_success
            assert "1 missing file" in client.get("/api/state").json()["status"]["message"]
            again: Response = client.post("/api/results/missing/delete", json=body)
            assert not again.is_success
            assert client.get("/api/results/missing").json()["file_count"] in (0, 1)  # until the save has run
        part_names: list[str] = [path.name for path in (self.data_directory / "results").rglob("*.ovirresults")]
        assert len(part_names) == 2

    def test_results_another_program_holds_are_kept_and_read_later(self, monkeypatch: pytest.MonkeyPatch) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        saved_results: SavedResults = self._saved_results(store, library)
        paths: list[Path] = [self.folder / name for name in self.names]
        with monkeypatch.context() as patch:
            self._hold(patch, store, "a.png")
            restored: RestoredMedia = saved_results.read(paths)
            assert restored.unread_paths == {self.folder / "a.png"}
            assert restored.set_aside_parts is None
            saved_results.restore(restored, paths)
        catalog: ResultCatalog = library.catalog_of(self.profile)
        assert {key.path.name for key in catalog.frame_keys} == {"b.png", "c.png"}
        self._record(library, "b.png", "dog")
        store.write(store.snapshot(library))
        assert self._saved_names() == set(self.names)
        saved_results.restore(saved_results.read(paths), paths)
        stored: StoredResult | None = catalog.stored_of(self._key("a.png"))
        assert stored is not None and stored.rejected_indices == frozenset({0})
        store.write(store.snapshot(library))
        assert self._saved_names() == set(self.names)

    def test_new_result_moves_the_held_one_out(self, monkeypatch: pytest.MonkeyPatch) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        with monkeypatch.context() as patch:
            self._hold(patch, store, "a.png")
            _ = store.read_media([self.folder / "a.png"])
            self._record(library, "a.png", "dog")
            store.write(store.snapshot(library))
        assert self._saved_names() == set(self.names)
        saved_results: SavedResults = self._saved_results(store, library)
        saved_results.add_late(store.take_late_media())
        [kept] = list(self.data_directory.glob("results.unreadable-*"))
        assert len(list(kept.rglob("*.ovirresults"))) == 1

    def test_new_result_takes_over_the_rejections_of_one_read_late(self, monkeypatch: pytest.MonkeyPatch) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        saved_results: SavedResults = self._saved_results(store, library)
        paths: list[Path] = [self.folder / "a.png"]
        with monkeypatch.context() as patch:
            self._hold(patch, store, "a.png")
            saved_results.restore(saved_results.read(paths), paths)
        self._record(library, "a.png")
        store.write(store.snapshot(library))
        saved: StoredResult | None = (
            ResultsStore(self.data_directory).load().catalog_of(self.profile).stored_of(self._key("a.png"))
        )
        assert saved is not None and saved.rejected_indices == frozenset({0})
        saved_results.add_late(store.take_late_media())
        assert store.take_late_media() == ()
        live: StoredResult | None = library.catalog_of(self.profile).stored_of(self._key("a.png"))
        assert live is not None and live.rejected_indices == frozenset({0})
        assert not list(self.data_directory.glob("results.unreadable-*"))

    def test_reopened_file_takes_over_the_rejections_before_the_save(self, monkeypatch: pytest.MonkeyPatch) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        saved_results: SavedResults = self._saved_results(store, library)
        paths: list[Path] = [self.folder / "a.png"]
        with monkeypatch.context() as patch:
            self._hold(patch, store, "a.png")
            saved_results.restore(saved_results.read(paths), paths)
        self._record(library, "a.png")
        saved_results.restore(saved_results.read(paths), paths)
        live: StoredResult | None = library.catalog_of(self.profile).stored_of(self._key("a.png"))
        assert live is not None and live.rejected_indices == frozenset({0})

    @pytest.mark.parametrize("is_held_first", [True, False])
    def test_saving_goes_on_after_a_result_file_vanished(
        self, is_held_first: bool, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        store: ResultsStore = ResultsStore(self.data_directory)
        library: ResultLibrary = store.load_profiles()
        [part] = [path for path in store.path.rglob("*.ovirresults") if path.stem == self._digest("a.png")]
        with monkeypatch.context() as patch:
            if is_held_first:
                self._hold(patch, store, "a.png")
                _ = store.read_media([self.folder / "a.png"])
            part.unlink()
            monkeypatch.setattr(ResultsFolder, "RETRY_SECONDS", 0.0)
            restored: RestoredMedia = store.read_media([self.folder / "a.png"])
            assert restored.unread_paths == frozenset()
        self._record(library, "a.png", "dog")
        store.write(store.snapshot(library))
        assert self._saved_names() == set(self.names)

    def test_results_without_their_index_are_set_aside(self) -> None:
        (self.data_directory / "results" / "profiles.json").unlink()
        store: ResultsStore = ResultsStore(self.data_directory)
        with pytest.raises(ValueError, match="without their index"):
            _ = store.load_profiles()
        assert len(list(store.set_aside().rglob("*.ovirresults"))) == len(self.names)

    @staticmethod
    def _saved_results(store: ResultsStore, library: ResultLibrary) -> SavedResults:
        notifier: StatusNotifier = StatusNotifier()
        saver: DeferredSaver[ResultsSnapshot] = DeferredSaver(
            ManualTaskScheduler(), 1.0, lambda: store.snapshot(library), store.write, lambda error: None
        )
        return SavedResults(store, library, saver, notifier)

    def _digest(self, name: str) -> str:
        return hashlib.sha256(os.fsencode(self.folder / name)).hexdigest()[: ResultsFolder.DIGEST_LENGTH]

    def _hold(self, patch: pytest.MonkeyPatch, store: ResultsStore, name: str) -> None:
        digest: str = self._digest(name)
        read: Callable[..., object] = ZipManifest.read_with

        def held(archive: ZipManifest, reader: Callable[..., object]) -> object:
            if archive._path.name.startswith(digest):
                raise PermissionError(13, "The file is being used by another process")
            return read(archive, reader)

        patch.setattr(ZipManifest, "read_with", held)
        patch.setattr(ResultsFolder, "RETRY_SECONDS", 0.0)

    @contextmanager
    def _client(self) -> Iterator[TestClient]:
        application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(self.data_directory),
            [],
            self.folder,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
            FakeRecognizerSession(),
        )
        with TestClient(application.build()) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            assert client.put("/api/inference", json={"mode": "all", "is_auto": False}).is_success
            yield client

    def _open(self, client: TestClient, name: str) -> None:
        assert client.post("/api/media/open", json={"paths": [str(self.folder / name)]}).is_success

    @staticmethod
    def _finding_acceptance(client: TestClient) -> dict[str, list[bool]]:
        pictures: list[dict[str, object]] = client.get("/api/results").json()["pictures"]
        acceptance: dict[str, list[bool]] = {}
        for picture in pictures:
            findings: object = picture["findings"]
            assert isinstance(findings, list)
            acceptance[str(picture["name"])] = [finding["is_accepted"] for finding in findings]
        return acceptance
