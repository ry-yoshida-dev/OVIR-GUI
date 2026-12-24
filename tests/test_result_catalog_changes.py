from pathlib import Path

from ovir_gui.data_types import ImageSize
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptSignature
from ovir_gui.result_library import ResultCatalog
from ovir_gui.results import FrameResult, RecognitionTask

VIDEO: Path = Path("clip.mp4")


class TestResultCatalogChanges:
    """
    The catalog tells which frames of a video changed since a revision, unless a result was removed, and its snapshot
    stays as it was.
    """

    @staticmethod
    def _record(catalog: ResultCatalog, *frame_indices: int) -> None:
        result: FrameResult = FrameResult(task=RecognitionTask.DETECTION, image_size=ImageSize(4, 4))
        for frame_index in frame_indices:
            catalog.record(FrameKey(VIDEO, frame_index), result, PromptSignature(()), MediaStamp(0, 0))

    def test_new_and_replaced_frames_are_told_in_frame_order(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        self._record(catalog, 0, 5, 10)
        revision: int = catalog.revision_of(VIDEO)
        assert catalog.frames_changed_since(VIDEO, revision) == []
        self._record(catalog, 15, 5)
        assert catalog.frames_changed_since(VIDEO, revision) == [5, 15]
        assert catalog.frames_changed_since(VIDEO, 0) == [0, 5, 10, 15]

    def test_removed_frame_needs_every_frame_again(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        self._record(catalog, 0, 5)
        revision: int = catalog.revision_of(VIDEO)
        catalog.remove(FrameKey(VIDEO, 5))
        assert catalog.frames_changed_since(VIDEO, revision) is None
        later: int = catalog.revision_of(VIDEO)
        self._record(catalog, 5)
        assert catalog.frames_changed_since(VIDEO, later) == [5]

    def test_revision_of_another_catalog_is_not_followed(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        self._record(catalog, 0)
        assert catalog.frames_changed_since(VIDEO, 7) is None

    def test_snapshot_does_not_follow_later_changes(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        self._record(catalog, 0, 5)
        snapshot: ResultCatalog = catalog.snapshot()
        revision: int = snapshot.revision_of(VIDEO)
        self._record(catalog, 10)
        catalog.remove(FrameKey(VIDEO, 0))
        assert snapshot.frame_indices_of(VIDEO) == [0, 5]
        assert [key.frame_index for key in snapshot.keys_of(VIDEO)] == [0, 5]
        assert len(snapshot.stored_in(VIDEO)) == len(snapshot) == 2
        assert snapshot.revision_of(VIDEO) == revision
        assert snapshot.frames_changed_since(VIDEO, revision) == []
