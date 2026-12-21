import json
import shutil
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np
import pytest

from ovir_gui.data_types import ImageSize, JsonValue, UInt8Array
from ovir_gui.inference import ModelProfile
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptSignature, QueriedClass
from ovir_gui.result_library import ResultCatalog, ResultLibrary, StoredResult
from ovir_gui.results import (
    FrameResult,
    InstanceMask,
    PixelBox,
    RecognitionTask,
    RecognizedInstance,
)
from ovir_gui.storage import ResultsArchive, ResultsSnapshot, ResultsStore

MISSING: Path = Path("/ovir-gui-missing-drive")
STAMP: MediaStamp = MediaStamp(mtime_ns=1, size=2)
SIGNATURE: PromptSignature = PromptSignature(
    (QueriedClass(name="car", phrases=frozenset({"car"}), reference_boxes=frozenset()),)
)


def segmentation_profile() -> ModelProfile:
    return ModelProfile(RecognitionTask.SEGMENTATION, "sam2", "hiera_tiny", "weights", "cpu", "fp32", ())


def detection_profile() -> ModelProfile:
    return ModelProfile(RecognitionTask.DETECTION, "owlv2", "base", "weights", "cpu", "fp32", ())


def segmentation_result(confidence: float) -> FrameResult:
    dense: np.ndarray = np.zeros((16, 24), dtype=bool)
    dense[2:8, 3:9] = True
    mask: InstanceMask | None = InstanceMask.from_dense(dense)
    assert mask is not None
    return FrameResult(
        task=RecognitionTask.SEGMENTATION,
        image_size=ImageSize(24, 16),
        instances=(
            RecognizedInstance("car", "car", confidence, PixelBox(3.0, 2.0, 9.0, 8.0), mask),
            RecognizedInstance("car", "car", confidence / 2, PixelBox(3.0, 2.0, 9.0, 8.0), mask),
        ),
    )


def record(library: ResultLibrary, profile: ModelProfile, frame_key: FrameKey) -> None:
    library.record(profile, frame_key, segmentation_result(0.8), SIGNATURE, STAMP)


class WrittenParts:
    """Records the part files written while it is installed."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, store: ResultsStore) -> None:
        self.paths: list[str] = []
        original_write: Callable[[ResultsArchive, dict[str, JsonValue], Sequence[UInt8Array]], None] = (
            ResultsArchive.write
        )

        def write(archive: ResultsArchive, manifest: dict[str, JsonValue], mask_bits: Sequence[UInt8Array]) -> None:
            self.paths.append(archive.path.relative_to(store.path).as_posix())
            original_write(archive, manifest, mask_bits)

        monkeypatch.setattr(ResultsArchive, "write", write)

    def taken(self) -> list[str]:
        taken: list[str] = sorted(self.paths)
        self.paths.clear()
        return taken


class TestIncrementalResultsSave:
    """
    Saving results writes only the parts whose pictures changed, deletes the parts whose pictures are gone, survives a
    failed write, and moves results saved in the single archive of earlier versions into the folder.
    """

    def test_only_changed_parts_are_written(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        profile: ModelProfile = segmentation_profile()
        library: ResultLibrary = ResultLibrary()
        for name in ("a.png", "b.png"):
            record(library, profile, FrameKey(MISSING / name))
        for frame_index in (0, 255, 256, 600):
            record(library, profile, FrameKey(MISSING / "clip.mp4", frame_index))
        store: ResultsStore = ResultsStore(tmp_path / "data")
        written: WrittenParts = WrittenParts(monkeypatch, store)
        store.write(store.snapshot(library))
        assert len(written.taken()) == 5  # two images and three runs of video frames
        index_text: str = (store.path / "profiles.json").read_text("utf-8")

        record(library, profile, FrameKey(MISSING / "c.png"))
        record(library, profile, FrameKey(MISSING / "clip.mp4", 601))
        library.catalog_of(profile).set_accepted(FrameKey(MISSING / "a.png"), [1], False)
        (store.path / "profiles.json").unlink()
        store.write(store.snapshot(library))
        assert len(written.taken()) == 3  # c.png, the run holding frame 601 and a.png
        assert not (store.path / "profiles.json").exists()  # the profiles did not change

        store.write(store.snapshot(library))
        assert written.taken() == []
        _ = (store.path / "profiles.json").write_text(index_text, "utf-8")
        assert self._pictures(ResultsStore(tmp_path / "data").load()) == self._pictures(library)

    def test_nothing_is_written_after_loading_unchanged_results(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        library: ResultLibrary = ResultLibrary()
        for frame_index in range(0, 700, 7):
            record(library, segmentation_profile(), FrameKey(MISSING / "clip.mp4", frame_index))
        ResultsStore(tmp_path / "data").write(ResultsStore(tmp_path / "data").snapshot(library))
        store: ResultsStore = ResultsStore(tmp_path / "data")
        restored: ResultLibrary = store.load()
        written: WrittenParts = WrittenParts(monkeypatch, store)
        restored.apply_aggregation(restored.aggregation)
        store.write(store.snapshot(restored))
        assert written.taken() == []
        record(restored, segmentation_profile(), FrameKey(MISSING / "clip.mp4", 3))
        store.write(store.snapshot(restored))
        assert len(written.taken()) == 1

    def test_removed_pictures_and_profiles_leave_the_folder(self, tmp_path: Path) -> None:
        library: ResultLibrary = ResultLibrary()
        record(library, segmentation_profile(), FrameKey(MISSING / "a.png"))
        record(library, segmentation_profile(), FrameKey(MISSING / "b.png"))
        record(library, detection_profile(), FrameKey(MISSING / "a.png"))
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        library.catalog_of(segmentation_profile()).remove(FrameKey(MISSING / "b.png"))
        library.remove(detection_profile())
        store.write(store.snapshot(library))
        assert [path.relative_to(store.path).parts[0] for path in store.path.rglob("*.ovirresults")] == [
            segmentation_profile().key
        ]
        assert not (store.path / detection_profile().key).exists()
        restored: ResultLibrary = ResultsStore(tmp_path / "data").load()
        assert restored.profiles == (segmentation_profile(),)
        assert restored.catalog_of(segmentation_profile()).frame_keys == (FrameKey(MISSING / "a.png"),)

    def test_profile_order_and_empty_profiles_are_kept(self, tmp_path: Path) -> None:
        library: ResultLibrary = ResultLibrary()
        _ = library.add(detection_profile())
        record(library, segmentation_profile(), FrameKey(MISSING / "a.png"))
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        assert ResultsStore(tmp_path / "data").load().profiles == (detection_profile(), segmentation_profile())

    def test_a_failed_write_is_resumed(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        library: ResultLibrary = ResultLibrary()
        for name in ("a.png", "b.png", "c.png"):
            record(library, segmentation_profile(), FrameKey(MISSING / name))
        store: ResultsStore = ResultsStore(tmp_path / "data")
        original_write: Callable[[ResultsArchive, dict[str, JsonValue], Sequence[UInt8Array]], None] = (
            ResultsArchive.write
        )
        write_count: list[int] = [0]

        def failing_write(archive: ResultsArchive, manifest: dict[str, JsonValue], bits: Sequence[UInt8Array]) -> None:
            write_count[0] += 1
            if write_count[0] == 2:
                raise OSError("disk full")
            original_write(archive, manifest, bits)

        monkeypatch.setattr(ResultsArchive, "write", failing_write)
        with pytest.raises(OSError, match="disk full"):
            store.write(store.snapshot(library))
        store.write(store.snapshot(library))
        assert write_count[0] == 4  # the part written before the failure is not written again
        assert self._pictures(ResultsStore(tmp_path / "data").load()) == self._pictures(library)

    def test_unknown_files_in_the_folder_are_removed(self, tmp_path: Path) -> None:
        library: ResultLibrary = ResultLibrary()
        record(library, segmentation_profile(), FrameKey(MISSING / "a.png"))
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        leftover: Path = store.path / segmentation_profile().key / ".a.ovirresults.partial"
        orphan: Path = store.path / "0123456789abcdef" / "a.ovirresults"
        orphan.parent.mkdir()
        _ = leftover.write_bytes(b"")
        _ = orphan.write_bytes(b"")
        reloaded: ResultsStore = ResultsStore(tmp_path / "data")
        restored: ResultLibrary = reloaded.load()
        record(restored, segmentation_profile(), FrameKey(MISSING / "b.png"))
        reloaded.write(reloaded.snapshot(restored))
        assert not leftover.exists()
        assert not orphan.parent.exists()

    def test_capture_takes_over_unchanged_results(self) -> None:
        library: ResultLibrary = ResultLibrary()
        record(library, segmentation_profile(), FrameKey(MISSING / "a.png"))
        record(library, detection_profile(), FrameKey(MISSING / "a.png"))
        store: ResultsStore = ResultsStore(Path("unused"))
        first: ResultsSnapshot = store.snapshot(library)
        record(library, segmentation_profile(), FrameKey(MISSING / "b.png"))
        second: ResultsSnapshot = store.snapshot(library)
        assert second.catalogs[1] is first.catalogs[1]
        assert second.catalogs[0].media[MISSING / "a.png"] is first.catalogs[0].media[MISSING / "a.png"]
        assert set(second.catalogs[0].media) == {MISSING / "a.png", MISSING / "b.png"}

    def test_archive_of_earlier_versions_loads_and_moves_into_the_folder(self, tmp_path: Path) -> None:
        store: ResultsStore = ResultsStore(tmp_path / "data")
        archive_path: Path = tmp_path / "data" / ResultsStore.EARLIER_FILE_NAME
        archive_path.parent.mkdir()
        _ = shutil.copyfile(Path(__file__).parent / "saved_data" / "results_version_4.ovirresults", archive_path)
        library: ResultLibrary = store.load()
        assert [profile.backend for profile in library.profiles] == ["sam2", "owlv2", "clip"]
        segmentation: ResultCatalog = library.catalog_of(library.profiles[0])
        assert segmentation.frame_indices_of(MISSING / "clip.mp4") == [0, 5, 300]
        rejected: StoredResult | None = segmentation.stored_of(FrameKey(MISSING / "clip.mp4", 5))
        assert rejected is not None
        assert rejected.rejected_indices == frozenset({1})
        assert all(instance.mask is not None for instance in rejected.result.instances)
        classified: StoredResult | None = library.catalog_of(library.profiles[2]).stored_of(FrameKey(MISSING / "b.png"))
        assert classified is not None
        assert classified.result.embedding_logits is not None
        assert classified.result.embedding_logits.layout.embeddings[1].template == "a photo of a {}."
        store.write(store.snapshot(library))
        assert not archive_path.exists()
        index: JsonValue = json.loads((store.path / "profiles.json").read_text("utf-8"))
        assert isinstance(index, dict)
        assert index["version"] == 5
        assert self._pictures(ResultsStore(tmp_path / "data").load()) == self._pictures(library)

    @staticmethod
    def _pictures(library: ResultLibrary) -> list[object]:
        pictures: list[object] = []
        for profile in library.profiles:
            catalog: ResultCatalog = library.catalog_of(profile)
            for frame_key in sorted(catalog.frame_keys, key=FrameKey.sort_key):
                stored: StoredResult | None = catalog.stored_of(frame_key)
                assert stored is not None
                logits: object = (
                    None
                    if stored.result.embedding_logits is None
                    else (stored.result.embedding_logits.layout, stored.result.embedding_logits.values.tolist())
                )
                pictures.append(
                    (
                        profile.key,
                        frame_key,
                        stored.media_stamp,
                        stored.signature,
                        stored.rejected_indices,
                        stored.result.image_size,
                        stored.result.class_scores,
                        logits,
                        [
                            (instance.class_name, instance.confidence, instance.box, instance.mask is None)
                            for instance in stored.result.instances
                        ],
                    )
                )
        return pictures
