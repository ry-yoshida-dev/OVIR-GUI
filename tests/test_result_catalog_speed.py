from pathlib import Path

from ovir_gui.data_types import ImageSize
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptSignature
from ovir_gui.result_library import ResultCatalog
from ovir_gui.results import FrameResult, RecognitionTask


class TestResultCatalogSpeed:
    """The typical time per picture follows the pictures recorded, replaced, reviewed and removed."""

    @staticmethod
    def _record(catalog: ResultCatalog, name: str, seconds: float | None) -> FrameKey:
        frame_key: FrameKey = FrameKey(Path(name))
        result: FrameResult = FrameResult(task=RecognitionTask.DETECTION, image_size=ImageSize(4, 4))
        catalog.record(frame_key, result, PromptSignature(()), MediaStamp(0, 0), seconds)
        return frame_key

    def test_slow_first_picture_does_not_distort_the_speed(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        for name, seconds in (("a.png", 9.0), ("b.png", 0.25), ("c.png", 0.25)):
            _ = self._record(catalog, name, seconds)
        assert catalog.median_inference_seconds == 0.25

    def test_pictures_without_a_time_are_left_out(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        _ = self._record(catalog, "a.png", None)
        assert catalog.median_inference_seconds is None
        _ = self._record(catalog, "b.png", 0.5)
        assert catalog.median_inference_seconds == 0.5

    def test_replaced_and_removed_pictures_are_forgotten(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        _ = self._record(catalog, "a.png", 1.0)
        first: FrameKey = self._record(catalog, "a.png", 0.5)
        second: FrameKey = self._record(catalog, "b.png", 0.25)
        assert catalog.median_inference_seconds == 0.375
        catalog.set_accepted(first, (), is_accepted=False)
        catalog.remove(first)
        assert catalog.median_inference_seconds == 0.25
        catalog.remove(second)
        assert catalog.median_inference_seconds is None
