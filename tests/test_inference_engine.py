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

from ovir_gui.inference import (
    DeviceAvailability,
    DeviceMemoryError,
    ModelSelector,
    ModelSetup,
    PresetCatalog,
    RecognitionModel,
)
from ovir_gui.media import FrameKey, LoadedPicture, MediaItem, PictureLoader
from ovir_gui.prompting import LabeledPrompt, PromptSignature
from ovir_gui.results import RecognitionTask
from ovir_gui.workspace import FailedPicture, InferenceEngine, InferenceJob, JobPurpose, JobSummary

BATCH_SIZE: int = 2
FRAME_COUNT: int = 6
SIDE: int = 16


def is_reading_thread_alive() -> bool:
    return any(thread.name == "picture-read-ahead" for thread in threading.enumerate())


class TestInferenceEngine:
    """
    Pictures read ahead of the recognition keep their order and their per-picture errors, a reading failure fails the
    job as before, and a cancelled job stops reading without leaving the reading thread behind. When the GPU runs out of
    memory, the same pictures are recognized again in halved mini-batches, the size that fits is reported once and kept
    for later jobs of the model. A picture the model fails on is left out, and only a model that failed on several
    pictures without recognizing any, or that does not load, fails the job.
    """

    @pytest.fixture(autouse=True)
    def engine(self, tmp_path: Path) -> Iterator[None]:
        self.directory: Path = tmp_path
        self.scheduler: QueuedTaskScheduler = QueuedTaskScheduler()
        self.listener: RecordingInferenceListener = RecordingInferenceListener()
        self.session: HeldRecognizerSession = HeldRecognizerSession()
        self.engine: InferenceEngine = InferenceEngine(self.scheduler, self.listener, self.session)
        self.selector: ModelSelector = ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect())
        self.setup: ModelSetup = self.selector.preset_setup(RecognitionTask.DETECTION, "grounding_dino", "llmdet_tiny")
        self.model: RecognitionModel = self._model_of(BATCH_SIZE)
        yield
        self.session.gate.set()
        self.engine.stop()
        assert self.engine.join(10.0)
        assert not is_reading_thread_alive()

    def _model_of(self, batch_size: int) -> RecognitionModel:
        return self.selector.model_of(replace(self.setup, overrides=self.setup.overrides.with_batch_size(batch_size)))

    def _run(self, frame_keys: Sequence[FrameKey], purpose: JobPurpose = JobPurpose.RUN_ALL) -> None:
        self.listener.summaries.clear()
        self.listener.failures.clear()
        self.engine.submit(self._job(frame_keys, purpose))
        self.scheduler.run_until(lambda: self.listener.is_ended)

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

    def _job(self, frame_keys: Sequence[FrameKey], purpose: JobPurpose = JobPurpose.RUN_ALL) -> InferenceJob:
        paths: set[Path] = {frame_key.path for frame_key in frame_keys}
        prompt: LabeledPrompt = LabeledPrompt(
            classes=(), class_signature=PromptSignature(()), query_kinds=self.model.supported_query_kinds
        )
        return InferenceJob(
            purpose=purpose,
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

    def test_pictures_out_of_gpu_memory_are_recognized_in_halved_mini_batches(self) -> None:
        self.model = self._model_of(8)
        self.session.memory_limit = 2
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(10)]
        self._run(frame_keys)
        assert self.listener.failures == []
        assert self.session.batch_sizes == [8, 4, 2, 2, 2, 2, 2]
        assert self.listener.recognized_keys == frame_keys
        assert self.listener.summaries[0].recognized_count == len(frame_keys)
        assert self.listener.reduced_batch_sizes == [2]

    def test_size_that_fits_is_kept_for_later_jobs_of_the_model(self) -> None:
        self.model = self._model_of(8)
        self.session.memory_limit = 2
        self._run([FrameKey(self._image(f"{index}.png"), None) for index in range(8)])
        self.session.batch_sizes.clear()
        self._run([FrameKey(self._image(f"later{index}.png"), None) for index in range(4)])
        assert self.session.batch_sizes == [2, 2]
        assert self.listener.reduced_batch_sizes == [2]
        self.model = self._model_of(4)
        self.session.batch_sizes.clear()
        self._run([FrameKey(self._image(f"other{index}.png"), None) for index in range(4)])
        assert self.session.batch_sizes == [4, 2, 2]
        assert self.listener.reduced_batch_sizes == [2, 2]

    def test_last_pictures_fewer_than_a_mini_batch_are_halved_below_their_count(self) -> None:
        self.model = self._model_of(8)
        self.session.memory_limit = 2
        self._run([FrameKey(self._image(f"{index}.png"), None) for index in range(3)])
        assert self.session.batch_sizes == [3, 2, 1]
        assert self.listener.failures == []
        assert self.listener.reduced_batch_sizes == [2]

    def test_video_frames_out_of_gpu_memory_are_recognized_one_at_a_time(self) -> None:
        self.model = self._model_of(4)
        self.session.memory_limit = 1
        frame_keys: list[FrameKey] = [FrameKey(self._video(), index) for index in range(FRAME_COUNT)]
        self._run(frame_keys)
        assert self.listener.failures == []
        assert self.listener.recognized_keys == frame_keys
        assert self.listener.reduced_batch_sizes == [1]

    def test_picture_the_model_fails_on_is_left_out(self) -> None:
        self.model = self._model_of(4)
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(6)]
        self.session.failing_names["1.png"] = RuntimeError("shapes do not match")
        self._run(frame_keys)
        assert self.session.batch_sizes == [4, 1, 1, 1, 1, 2]
        assert self.listener.failures == []
        assert self.listener.recognized_keys == [key for key in frame_keys if key.path.name != "1.png"]
        summary: JobSummary = self.listener.summaries[0]
        assert summary.failed_pictures == (FailedPicture(frame_keys[1], "RuntimeError: shapes do not match"),)
        assert summary.recognized_count == len(frame_keys) - 1

    def test_any_number_of_failures_is_left_out_once_the_model_recognized_a_picture(self) -> None:
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(9)]
        for index in range(2, 8):
            self.session.failing_names[f"{index}.png"] = RuntimeError("broken")
        self._run(frame_keys)
        assert self.listener.failures == []
        assert self.listener.recognized_keys == [*frame_keys[:2], frame_keys[8]]
        assert [picture.frame_key for picture in self.listener.summaries[0].failed_pictures] == frame_keys[2:8]

    @pytest.mark.parametrize("is_memory_short", [False, True])
    def test_working_model_failing_on_many_pictures_in_a_row_fails_the_job(
        self, is_memory_short: bool, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(InferenceEngine, "PROVEN_FAILURE_LIMIT", 4)
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(12)]
        for index in (1, 2, 3, *range(5, 12)):
            self.session.failing_names[f"{index}.png"] = (
                DeviceMemoryError("too large") if is_memory_short else RuntimeError("device lost")
            )
        self._run(frame_keys)
        assert self.listener.recognized_keys == [frame_keys[0], frame_keys[4]]
        # Pictures too large for the GPU tell nothing about the model.
        assert len(self.listener.failures) == (0 if is_memory_short else 1)
        if not is_memory_short:
            assert [picture.frame_key for picture in self.listener.failed_pictures][-1] == frame_keys[8]

    def test_pictures_left_out_earlier_do_not_stop_a_later_job_of_a_working_model(self) -> None:
        self._run([FrameKey(self._image("first.png"), None)])
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(5)]
        for index in range(4):
            self.session.failing_names[f"{index}.png"] = RuntimeError("broken")
        self._run(frame_keys)
        assert self.listener.failures == []
        assert self.listener.recognized_keys[-1] == frame_keys[4]

    def test_model_failing_on_the_first_pictures_fails_the_job(self) -> None:
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(8)]
        for frame_key in frame_keys:
            self.session.failing_names[frame_key.path.name] = RuntimeError("broken")
        self._run(frame_keys)
        assert self.listener.recognized_keys == []
        assert self.listener.failures == [f"{frame_keys[2].label}: RuntimeError: broken"]
        assert [picture.frame_key for picture in self.listener.failed_pictures] == frame_keys[:3]
        assert self.engine.is_idle

    def test_failures_of_an_unproven_model_are_counted_across_background_jobs(self) -> None:
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(3)]
        for frame_key in frame_keys:
            self.session.failing_names[frame_key.path.name] = RuntimeError("broken")
        for frame_key in frame_keys[:2]:
            self._run([frame_key], JobPurpose.BACKGROUND)
            assert self.listener.failures == []
        self._run(frame_keys[2:], JobPurpose.BACKGROUND)
        assert len(self.listener.failures) == 1

    def test_model_that_does_not_load_fails_the_job_at_once(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def failing_load(_: RecognitionModel) -> None:
            raise OSError("no such weights")

        monkeypatch.setattr(self.session, "is_loaded_for", lambda _: False)
        monkeypatch.setattr(self.session, "load", failing_load)
        self._run([FrameKey(self._image(f"{index}.png"), None) for index in range(4)])
        assert self.listener.failures == ["OSError: no such weights"]
        assert self.listener.failed_pictures == ()
        assert self.session.batch_sizes == []

    def test_picture_too_large_for_the_gpu_is_left_out_and_does_not_shrink_later_mini_batches(self) -> None:
        self.model = self._model_of(4)
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(8)]
        self.session.failing_names["0.png"] = DeviceMemoryError("CUDA out of memory")
        self._run(frame_keys)
        assert self.session.batch_sizes == [4, 2, 1, 3, 4]
        assert self.listener.recognized_keys == frame_keys[1:]
        assert self.listener.reduced_batch_sizes == []
        assert [picture.frame_key for picture in self.listener.summaries[0].failed_pictures] == frame_keys[:1]

    def test_first_pictures_too_large_for_the_gpu_do_not_stop_the_others(self) -> None:
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(6)]
        for index in range(4):
            self.session.failing_names[f"{index}.png"] = DeviceMemoryError("CUDA out of memory")
        self._run(frame_keys)
        assert self.listener.failures == []
        assert self.listener.recognized_keys == frame_keys[4:]
        assert [picture.frame_key for picture in self.listener.summaries[0].failed_pictures] == frame_keys[:4]

    def test_gpu_too_small_for_any_picture_leaves_out_all(self) -> None:
        self.session.memory_limit = 0
        frame_keys: list[FrameKey] = [FrameKey(self._image(f"{index}.png"), None) for index in range(6)]
        self._run(frame_keys)
        assert self.listener.failures == []
        assert self.listener.recognized_keys == []
        assert [picture.frame_key for picture in self.listener.summaries[0].failed_pictures] == frame_keys
        assert self.listener.reduced_batch_sizes == []

    def test_size_that_fits_is_tried_anew_for_smaller_pictures(self) -> None:
        self.model = self._model_of(8)
        self.session.memory_limit = 2
        self._run([FrameKey(self._image(f"{index}.png"), None) for index in range(8)])
        self.session.memory_limit = None
        self.session.batch_sizes.clear()
        self.model = self.model.with_picture_long_side_limit(256)
        self._run([FrameKey(self._image(f"later{index}.png"), None) for index in range(8)])
        assert self.session.batch_sizes == [8]
