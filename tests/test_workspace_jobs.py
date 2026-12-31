import logging
from collections.abc import Iterator
from dataclasses import replace
from functools import partial
from pathlib import Path

import cv2
import numpy as np
import pytest
from held_recognizer_session import HeldRecognizerSession
from PIL import Image
from queued_task_scheduler import QueuedTaskScheduler

from ovir_gui.inference import (
    DeviceAvailability,
    ModelProfile,
    ModelSelector,
    ModelSetup,
    PresetCatalog,
    RecognitionModel,
    WeightsAccess,
    WeightsAccessError,
)
from ovir_gui.media import FrameKey, InferenceMode
from ovir_gui.prompting import ReferenceBox, ReferenceImage
from ovir_gui.result_library import ResultCatalog, StoredResult
from ovir_gui.results import RecognitionTask
from ovir_gui.review import ClassThresholds, DuplicateSuppression
from ovir_gui.storage import ClassSet
from ovir_gui.workspace import MediaState, Workspace, WorkspaceStores


class TestWorkspaceJobs:
    """
    The background goes on after foreground jobs and superseded failures, a job resumed after a login uses the
    current classes, and classes keep their reference images and review criteria.
    """

    PICTURE_COUNT: int = 4

    @pytest.fixture(autouse=True)
    def opened_workspace(self, tmp_path: Path) -> Iterator[None]:
        self.data_directory: Path = tmp_path / "data"
        self.media_directory: Path = tmp_path / "media"
        self.media_directory.mkdir()
        for index in range(self.PICTURE_COUNT):
            _ = cv2.imwrite(str(self.media_directory / f"{index}.png"), np.full((32, 48, 3), index, dtype=np.uint8))
        self.scheduler: QueuedTaskScheduler = QueuedTaskScheduler()
        self.session: HeldRecognizerSession = HeldRecognizerSession()
        self.workspace: Workspace = self._start()
        self.workspace.set_inference(InferenceMode.ALL, False)
        self.workspace.media_list.open_paths([self.media_directory])
        self.scheduler.run_until(lambda: len(self.workspace.media) == self.PICTURE_COUNT)
        yield
        self.session.gate.set()
        self.workspace.jobs.stop()
        assert self.workspace.jobs.join(10.0)

    def _start(self) -> Workspace:
        return Workspace(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(self.data_directory),
            self.scheduler,
            self.session,
        )

    def _restarted_class_set(self, task: RecognitionTask) -> ClassSet:
        restarted: Workspace = self._start()
        restarted.jobs.stop()
        assert restarted.jobs.join(10.0)
        return restarted.workbench.class_set_of(task)

    def _is_recognized_after(self, call_count: int) -> bool:
        return len(self.session.batch_sizes) > call_count and not self.workspace.is_busy

    def _is_everything_recognized(self) -> bool:
        return all(status.state is MediaState.DONE for status in self.workspace.read_model.media_statuses().values())

    def test_background_goes_on_after_a_job_during_which_it_was_turned_on(self) -> None:
        self.session.gate.clear()
        _ = self.workspace.jobs.run_current(True)
        assert self.session.started.wait(10.0)
        self.workspace.set_inference(InferenceMode.ALL, True)
        self.session.gate.set()
        self.scheduler.run_until(self._is_everything_recognized)

    @pytest.mark.parametrize("is_renamed", [True, False])
    def test_rejection_survives_renaming_a_class_and_undoing_its_removal(self, is_renamed: bool) -> None:
        self.workspace.set_inference(InferenceMode.ALL, True)
        self.scheduler.run_until(self._is_everything_recognized)
        key: FrameKey = self.workspace.media[0].key_at(0)
        self.workspace.profiles.set_accepted({key: [2]}, False)
        assert self._rejected_classes(key) == {"dog"}
        if is_renamed:
            self.workspace.edit_classes(lambda bench: bench.rename_class(2, "puppy"))
            self.scheduler.run_until(self._is_everything_recognized)
            assert self._rejected_classes(key) == {"puppy"}
            return
        self.workspace.edit_classes(lambda bench: bench.remove(("dog",), (), ()))
        self.scheduler.run_until(self._is_everything_recognized)
        self.workspace.undo_classes()
        self.scheduler.run_until(self._is_everything_recognized)
        assert self._rejected_classes(key) == {"dog"}

    def _rejected_classes(self, key: FrameKey) -> set[str]:
        catalog: ResultCatalog | None = self.workspace.read_model.shown_catalog()
        stored: StoredResult | None = None if catalog is None else catalog.stored_of(key)
        assert stored is not None
        return {stored.result.instances[index].class_name for index in stored.rejected_indices}

    def test_job_stuck_after_a_cancel_tells_where_the_worker_is(self, caplog: pytest.LogCaptureFixture) -> None:
        self.session.gate.clear()
        _ = self.workspace.jobs.run_current(True)
        assert self.session.started.wait(10.0)
        self.workspace.jobs.cancel()
        with caplog.at_level(logging.WARNING, logger="ovir_gui.workspace.jobs.engine"):
            self.scheduler.run_delayed()
        assert "still runs" in caplog.text
        assert "in recognize" in caplog.text
        caplog.clear()
        self.session.gate.set()
        self.scheduler.run_until(lambda: not self.workspace.jobs.is_busy)
        self.workspace.jobs.cancel()
        with caplog.at_level(logging.WARNING, logger="ovir_gui.workspace.jobs.engine"):
            self.scheduler.run_delayed()
        assert "still runs" not in caplog.text

    @pytest.mark.parametrize(
        "error", [RuntimeError("out of memory"), WeightsAccessError("owner/model", WeightsAccess.LOGIN_NEEDED)]
    )
    def test_failure_of_a_model_no_longer_chosen_does_not_stop_the_new_one(self, error: Exception) -> None:
        self.session.errors[self.workspace.models.current_model().preset.label] = error
        self.session.gate.clear()
        self.workspace.set_inference(InferenceMode.ALL, True)
        assert self.session.started.wait(10.0)
        self.workspace.models.select_preset("owl_vit", "v2_base_patch16")
        self.session.gate.set()
        self.scheduler.run_until(self._is_everything_recognized)
        assert self.workspace.jobs.background_pause_reason is None
        assert self.workspace.jobs.access_repository is None

    def test_background_goes_on_past_a_picture_the_model_fails_on(self) -> None:
        self.session.failing_names["1.png"] = RuntimeError("broken")
        self.workspace.set_inference(InferenceMode.ALL, True)
        self.scheduler.run_until(lambda: self.session.recognized_count == self.PICTURE_COUNT - 1)
        self.scheduler.run_until(lambda: self.workspace.jobs.is_worker_idle)
        assert self.workspace.jobs.background_pause_reason is None
        states: dict[str, MediaState] = {
            path.name: status.state for path, status in self.workspace.read_model.media_statuses().items()
        }
        assert states.pop("1.png") is MediaState.FAILED
        assert set(states.values()) == {MediaState.DONE}
        assert "1.png: RuntimeError: broken" in self.workspace.notifier.status_message

    def test_picture_failing_with_classes_edited_meanwhile_is_tried_again(self) -> None:
        self.session.failing_names["1.png"] = RuntimeError("broken")
        self.session.gate.clear()
        self.workspace.set_inference(InferenceMode.ALL, True)
        assert self.session.started.wait(10.0)
        self.scheduler.run_until(lambda: self.workspace.jobs.background_progress is not None)
        self.workspace.edit_classes(lambda workbench: workbench.add_class(0, "giraffe"))
        self.session.gate.set()

        def is_failed() -> bool:
            return self.workspace.jobs.is_worker_idle and self._state_of("1.png") is MediaState.FAILED

        self.scheduler.run_until(is_failed)
        tried_count: int = len(self.session.batch_sizes)
        assert tried_count > 1
        self.session.failing_names.clear()
        self.workspace.edit_classes(lambda workbench: workbench.add_class(0, "zebra"))
        self.scheduler.run_until(self._is_everything_recognized)

    def test_removing_the_profile_being_recognized_drops_what_was_on_its_way(self) -> None:
        self.session.gate.clear()
        self.workspace.set_inference(InferenceMode.ALL, False)
        _ = self.workspace.jobs.run_all(True)
        assert self.session.started.wait(10.0)
        profile: ModelProfile | None = self.workspace.shown_profile
        assert profile is not None
        self.workspace.profiles.remove((profile,))
        self.session.gate.set()
        self.scheduler.run_until(lambda: not self.workspace.is_busy)
        assert self.workspace.shown_profile is None
        assert self.workspace.read_model.task_profiles() == ()
        _ = self.workspace.jobs.run_all(True)
        self.scheduler.run_until(self._is_everything_recognized)
        assert self.workspace.shown_profile == profile

    def _state_of(self, name: str) -> MediaState:
        statuses = self.workspace.read_model.media_statuses()
        return statuses[self.media_directory.resolve() / name].state

    def test_run_failing_on_its_only_picture_is_reported_without_pausing(self) -> None:
        self.session.failing_names["0.png"] = RuntimeError("broken")
        _ = self.workspace.jobs.run_current(True)
        self.scheduler.run_until(lambda: not self.workspace.is_busy)
        assert self.workspace.notifier.status_message == "Infer failed."
        assert [picture.frame_key.path.name for picture in self.workspace.jobs.failed_pictures] == ["0.png"]
        assert self.workspace.jobs.background_pause_reason is None

    def test_gpu_out_of_memory_is_told_in_the_status(self) -> None:
        setup: ModelSetup = self.workspace.models.setup
        self.workspace.models.select_model(replace(setup, overrides=setup.overrides.with_batch_size(4)))
        self.session.memory_limit = 1
        self.workspace.set_inference(InferenceMode.ALL, True)
        self.scheduler.run_until(self._is_everything_recognized)
        assert self.workspace.jobs.background_pause_reason is None
        assert (
            self.workspace.notifier.status_message
            == "GPU memory ran out; recognizing 1 picture at a time instead of 4."
        )

    def test_job_resumed_after_a_login_uses_the_current_classes(self) -> None:
        model: RecognitionModel = self.workspace.models.current_model()
        self.session.errors[model.preset.label] = WeightsAccessError(
            model.downloaded_weights_paths[0], WeightsAccess.LOGIN_NEEDED
        )
        _ = self.workspace.jobs.run_current(True)
        self.scheduler.run_until(lambda: self.workspace.jobs.access_repository is not None)
        self.workspace.edit_classes(lambda bench: bench.add_class(0, "bicycle"))
        self.session.errors.clear()
        self.workspace.jobs.resume_after_access()
        self.scheduler.run_until(lambda: self.session.recognized_count > 0 and not self.workspace.is_busy)
        current: FrameKey | None = self.workspace.current_key
        profile: ModelProfile | None = self.workspace.shown_profile
        assert current is not None
        assert self.workspace.read_model.up_to_date_check(profile)(current)

    def test_reference_images_survive_a_restart(self) -> None:
        picture: Image.Image = Image.new("RGB", (20, 10), (200, 30, 40))
        reference: ReferenceImage = ReferenceImage.from_image("car.png", picture)
        box: ReferenceBox = ReferenceBox(reference, "car", 1.0, 1.0, 8.0, 8.0)
        self.workspace.edit_classes(lambda bench: bench.add_reference_boxes([box], picture))
        self.workspace.save_now()
        restored: ClassSet = self._restarted_class_set(RecognitionTask.DETECTION)
        assert restored.reference_images == (reference,)
        assert restored.reference_boxes == (box,)

    def test_class_list_of_an_earlier_version_is_restored(self) -> None:
        self.workspace.save_now()
        _ = (self.data_directory / "last_classes_classification.txt").write_text("indoor: inside, room\noutdoor\n")
        restored: ClassSet = self._restarted_class_set(RecognitionTask.CLASSIFICATION)
        assert [definition.name for definition in restored.classes] == ["indoor", "outdoor"]
        assert restored.classes[0].text_queries == ("inside", "room")

    def test_renamed_class_keeps_its_review_criteria(self) -> None:
        self.workspace.review.set_class_thresholds(
            ClassThresholds(0.1, {"car": 0.6}, {"car": {"car": 0.7, "suv": 0.8}})
        )
        self.workspace.review.set_duplicate_suppression(DuplicateSuppression(True, 0.5, {"car": 0.9}))
        self.workspace.edit_classes(lambda bench: bench.rename_class(1, "vehicle"))
        thresholds: ClassThresholds = WorkspaceStores.in_directory(self.data_directory).class_threshold_store.load()[
            RecognitionTask.DETECTION
        ]
        assert thresholds == self.workspace.review.class_thresholds
        assert thresholds.minimum_of("vehicle") == 0.6
        assert thresholds.minimum_of("vehicle", "suv") == 0.8
        assert self.workspace.review.duplicate_suppression.overlap_threshold_of("vehicle") == 0.9

    def test_profile_of_another_task_cannot_be_shown(self) -> None:
        _ = self.workspace.jobs.run_current(True)
        self.scheduler.run_until(lambda: self.session.recognized_count > 0 and not self.workspace.is_busy)
        detected: ModelProfile | None = self.workspace.shown_profile
        assert detected is not None
        self.workspace.select_task(RecognitionTask.CLASSIFICATION)
        with pytest.raises(ValueError):
            self.workspace.profiles.select(detected)
        assert self.workspace.shown_profile is None

    def test_removing_the_shown_profile_shows_the_chosen_models_results(self) -> None:
        recognized: list[ModelProfile] = []
        for family, preset_name in (
            ("owl_vit", "v1_base_patch16"),
            ("owl_vit", "v2_base_patch16"),
            ("owl_vit", "v1_base_patch32"),
        ):
            self.workspace.models.select_preset(family, preset_name)
            call_count: int = len(self.session.batch_sizes)
            _ = self.workspace.jobs.run_current(True)
            self.scheduler.run_until(partial(self._is_recognized_after, call_count))
            profile: ModelProfile | None = self.workspace.shown_profile
            assert profile is not None
            recognized.append(profile)
        self.workspace.models.select_preset("owl_vit", "v2_base_patch16")
        self.workspace.profiles.select(recognized[0])
        self.workspace.profiles.remove((recognized[0],))
        assert self.workspace.shown_profile == recognized[1]

    def test_restored_session_reports_only_the_files_it_opened(self) -> None:
        video_path: Path = self.media_directory / "clip.mp4"
        writer: cv2.VideoWriter = cv2.VideoWriter(str(video_path), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (48, 32))
        writer.write(np.zeros((32, 48, 3), dtype=np.uint8))
        writer.release()
        self.workspace.media_list.open_paths([video_path])
        self.scheduler.run_until(lambda: len(self.workspace.media) > self.PICTURE_COUNT)
        _ = video_path.write_bytes(b"not a video")
        (self.media_directory / "2.png").unlink()
        restarted: Workspace = self._start()
        restarted.media_list.restore_session()
        self.scheduler.run_until(lambda: bool(restarted.media))
        restarted.jobs.stop()
        assert restarted.jobs.join(10.0)
        assert [item.path.name for item in restarted.media] == ["0.png", "1.png", "3.png"]
        assert "Restored 3 files" in restarted.notifier.status_message
        assert "could not open clip.mp4" in restarted.notifier.status_message
