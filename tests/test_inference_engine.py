import threading
from collections.abc import Callable, Generator, Iterator, Sequence
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from held_recognizer_session import HeldRecognizerSession
from queued_task_scheduler import QueuedTaskScheduler
from recording_inference_listener import RecordingInferenceListener

from ovir_gui.inference import DeviceAvailability, ModelSelection, ModelSelector, PresetCatalog, RecognitionModel
from ovir_gui.media import FrameKey, LoadedPicture, MediaItem, PictureLoader
from ovir_gui.prompting import LabeledPrompt, PromptSignature
from ovir_gui.results import RecognitionTask
from ovir_gui.workspace import InferenceEngine, InferenceJob, JobPurpose

BATCH_SIZE: int = 2
FRAME_COUNT: int = 6
SIDE: int = 16


def is_reading_thread_alive() -> bool:
    return any(thread.name == "picture-read-ahead" for thread in threading.enumerate())


class TestInferenceEngine:
    """
    Pictures read ahead of the recognition keep their order and their per-picture errors, a reading failure fails the
    job as before, and a cancelled job stops reading without leaving the reading thread behind.
    """

    @pytest.fixture(autouse=True)
    def engine(self, tmp_path: Path) -> Iterator[None]:
        self.directory: Path = tmp_path
        self.scheduler: QueuedTaskScheduler = QueuedTaskScheduler()
        self.listener: RecordingInferenceListener = RecordingInferenceListener()
        self.session: HeldRecognizerSession = HeldRecognizerSession()
        self.engine: InferenceEngine = InferenceEngine(self.scheduler, self.listener, self.session)
        selector: ModelSelector = ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect())
        selection: ModelSelection = selector.selection_of(RecognitionTask.DETECTION, "grounding_dino", "llmdet_tiny")
        self.model: RecognitionModel = selector.model_of(replace(selection, batch_size=BATCH_SIZE))
        yield
        self.session.gate.set()
        self.engine.stop()
        assert self.engine.join(10.0)
        assert not is_reading_thread_alive()

    def _image(self, name: str) -> Path:
        path: Path = self.directory / name
        _ = cv2.imwrite(str(path), np.full((SIDE, SIDE, 3), 128, dtype=np.uint8))
        return path

    def _video(self) -> Path:
        path: Path = self.directory / "clip.mp4"
        writer: cv2.VideoWriter = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (SIDE, SIDE))
        for index in range(FRAME_COUNT):
            writer.write(np.full((SIDE, SIDE, 3), index * 30, dtype=np.uint8))
        writer.release()
        return path

    def _job(self, frame_keys: Sequence[FrameKey]) -> InferenceJob:
        paths: set[Path] = {frame_key.path for frame_key in frame_keys}
        prompt: LabeledPrompt = LabeledPrompt(
            classes=(), class_signature=PromptSignature(()), query_kinds=self.model.supported_query_kinds
        )
        return InferenceJob(
            purpose=JobPurpose.RUN_ALL,
            model=self.model,
            prompt=prompt,
            frame_keys=tuple(frame_keys),
            media={path: MediaItem.open(path) if path.suffix == ".mp4" else MediaItem.image(path) for path in paths},
        )

    def test_pictures_keep_their_order_and_unreadable_ones_are_reported(self) -> None:
        broken: Path = self.directory / "broken.png"
        _ = broken.write_bytes(b"not an image")
        video: Path = self._video()
        frames: list[FrameKey] = [FrameKey(video, index) for index in range(FRAME_COUNT)]
        frame_keys: list[FrameKey] = [
            FrameKey(self._image("a.png"), None),
            *frames[:3],
            FrameKey(broken, None),
            *frames[3:],
            FrameKey(self._image("b.png"), None),
        ]
        self.engine.submit(self._job(frame_keys))
        self.scheduler.run_until(lambda: self.listener.is_ended)
        assert self.listener.failures == []
        assert self.listener.recognized_keys == [key for key in frame_keys if key.path != broken]
        assert self.listener.summaries[0].unreadable_keys == (FrameKey(broken, None),)
        assert self.listener.summaries[0].recognized_count == len(frame_keys) - 1

    def test_reading_failure_fails_the_job(self, monkeypatch: pytest.MonkeyPatch) -> None:
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(5)]

        original_load: Callable[[PictureLoader, Sequence[FrameKey]], Generator[LoadedPicture]] = PictureLoader.load

        def failing_load(loader: PictureLoader, keys: Sequence[FrameKey]) -> Generator[LoadedPicture]:
            yield next(original_load(loader, keys))
            raise OSError("the disk went away")

        monkeypatch.setattr(PictureLoader, "load", failing_load)
        self.engine.submit(self._job(frame_keys))
        self.scheduler.run_until(lambda: self.listener.is_ended)
        assert self.listener.failures == ["OSError: the disk went away"]
        assert self.listener.recognized_keys == []

    def test_cancelled_job_stops_reading(self, monkeypatch: pytest.MonkeyPatch) -> None:
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(40)]
        read_keys: list[FrameKey] = []
        original_load: Callable[[PictureLoader, Sequence[FrameKey]], Generator[LoadedPicture]] = PictureLoader.load

        def counted_load(loader: PictureLoader, keys: Sequence[FrameKey]) -> Generator[LoadedPicture]:
            for picture in original_load(loader, keys):
                read_keys.append(picture.frame_key)
                yield picture

        monkeypatch.setattr(PictureLoader, "load", counted_load)
        self.session.gate.clear()
        job: InferenceJob = self._job(frame_keys)
        self.engine.submit(job)
        assert self.session.started.wait(10.0)
        self.engine.cancel()
        self.session.gate.set()
        self.scheduler.run_until(lambda: self.listener.is_ended)
        assert self.listener.summaries[0].is_cancelled
        assert self.listener.recognized_keys == frame_keys[:BATCH_SIZE]
        self.engine.stop()
        assert self.engine.join(10.0)
        assert not is_reading_thread_alive()
        assert len(read_keys) <= BATCH_SIZE * (1 + InferenceEngine.READ_AHEAD_BATCH_COUNT) + 1
