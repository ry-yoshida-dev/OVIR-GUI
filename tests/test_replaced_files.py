from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
import pytest
from held_recognizer_session import HeldRecognizerSession
from queued_task_scheduler import QueuedTaskScheduler

from ovir_gui.analysis import AnalysisSnapshot
from ovir_gui.export import ExportFormat, ExportOptions
from ovir_gui.inference import DeviceAvailability, ModelProfile, ModelSelector, PresetCatalog
from ovir_gui.media import FrameKey, InferenceMode, MediaItem, MediaKind, VideoInfo
from ovir_gui.result_library import ResultCatalog, StoredResult
from ovir_gui.results import RecognitionTask
from ovir_gui.workspace import (
    ExportRequest,
    MediaState,
    MediaStatus,
    ResultChange,
    Workspace,
    WorkspaceStores,
)


class TestReplacedFiles:
    """
    Results of open files replaced on disk are outdated, recognized again and left out of exports, while files out of
    reach keep theirs.
    """

    PICTURE_COUNT: int = 3

    @pytest.fixture(autouse=True)
    def opened_workspace(self, tmp_path: Path) -> Iterator[None]:
        self.directory: Path = tmp_path / "media"
        self.directory.mkdir()
        for index in range(self.PICTURE_COUNT):
            self._write_picture(self.directory / f"{index}.png", 48)
        self.scheduler: QueuedTaskScheduler = QueuedTaskScheduler()
        self.session: HeldRecognizerSession = HeldRecognizerSession()
        self.workspace: Workspace = Workspace(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(tmp_path / "data"),
            self.scheduler,
            self.session,
        )
        self.workspace.set_inference(InferenceMode.ALL, False)
        self.workspace.media_list.open_paths([self.directory])
        self.scheduler.run_until(lambda: len(self.workspace.media) == self.PICTURE_COUNT)
        self.workspace.watch_files()
        yield
        self.session.gate.set()
        self.workspace.stop()
        assert self.workspace.jobs.join(10.0)

    @staticmethod
    def _write_picture(path: Path, width: int) -> None:
        assert cv2.imwrite(str(path), np.zeros((32, width, 3), dtype=np.uint8))

    @staticmethod
    def _write_video(path: Path, frame_count: int) -> None:
        writer: cv2.VideoWriter = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (48, 32))
        for _ in range(frame_count):
            writer.write(np.zeros((32, 48, 3), dtype=np.uint8))
        writer.release()

    def _open_items(self) -> dict[Path, MediaItem]:
        return {item.path: item for item in self.workspace.media}

    def _status(self, name: str) -> MediaStatus:
        return self.workspace.read_model.media_statuses()[self.directory / name]

    def _infer_all(self) -> None:
        _ = self.workspace.jobs.run_all(False)
        self.scheduler.run_until(lambda: not self.workspace.is_busy)
        assert self._status("0.png").state is MediaState.DONE

    def _read_files_again(self) -> None:
        readings: list[None] = []
        self.scheduler.run_delayed()
        self.scheduler.run_blocking(lambda: None, readings.append, lambda _: None)
        self.scheduler.run_until(lambda: bool(readings))

    def test_result_of_an_overwritten_picture_is_outdated_until_it_is_inferred_again(self) -> None:
        self._infer_all()
        self._write_picture(self.directory / "0.png", 96)
        self._read_files_again()
        status: MediaStatus = self._status("0.png")
        assert status.state is MediaState.OUTDATED
        assert status.is_file_changed
        profile: ModelProfile | None = self.workspace.shown_profile
        catalog: ResultCatalog | None = self.workspace.read_model.shown_catalog()
        assert profile is not None and catalog is not None
        frame_key: FrameKey = FrameKey(self.directory / "0.png")
        stored: StoredResult | None = catalog.stored_of(frame_key)
        assert stored is not None
        change: ResultChange = self.workspace.read_model.change_check(profile)(frame_key, stored)
        assert change.description == "The file changed after it was inferred"
        assert self._status("1.png").state is MediaState.DONE
        recognized_count: int = self.session.recognized_count
        self._infer_all()
        assert self.session.recognized_count == recognized_count + 1
        self._read_files_again()
        assert self._status("0.png").state is MediaState.DONE

    def test_auto_inference_infers_an_overwritten_picture_again(self) -> None:
        self._infer_all()
        self.workspace.set_inference(InferenceMode.ALL, True)
        recognized_count: int = self.session.recognized_count
        self._write_picture(self.directory / "0.png", 96)
        self._read_files_again()
        self.scheduler.run_until(lambda: self._status("0.png").state is MediaState.DONE)
        assert self.session.recognized_count == recognized_count + 1

    def test_picture_replaced_while_closed_is_outdated_after_opening_it_again(self) -> None:
        self._infer_all()
        path: Path = self.directory / "0.png"
        self.workspace.media_list.close([path])
        self._write_picture(path, 96)
        self.workspace.media_list.open_paths([path])
        self.scheduler.run_until(lambda: path in self._open_items())
        self._read_files_again()
        assert self._status("0.png").state is MediaState.OUTDATED

    def test_result_of_a_file_out_of_reach_is_kept(self) -> None:
        self._infer_all()
        (self.directory / "0.png").unlink()
        self._read_files_again()
        assert self._status("0.png").state is MediaState.DONE

    def test_failed_picture_is_tried_again_after_it_was_replaced(self) -> None:
        self._read_files_again()
        self.session.failing_names["0.png"] = RuntimeError("broken")
        self.workspace.set_inference(InferenceMode.ALL, True)
        self.scheduler.run_until(lambda: self._status("0.png").state is MediaState.FAILED)
        self.scheduler.run_until(lambda: self.workspace.jobs.is_worker_idle)
        self.session.failing_names.clear()
        self._write_picture(self.directory / "0.png", 96)
        self._read_files_again()
        self.scheduler.run_until(lambda: self._status("0.png").state is MediaState.DONE)

    def test_replaced_video_is_read_again_in_every_task(self) -> None:
        path: Path = self.directory / "clip.mp4"
        self._write_video(path, 12)
        self.workspace.media_list.open_paths([path])
        self.scheduler.run_until(lambda: path in self._open_items())
        self.workspace.show(path, 11)
        self._read_files_again()
        first: RecognitionTask = self.workspace.models.current_model().task
        other: RecognitionTask = next(task for task in RecognitionTask if task is not first)
        self.workspace.select_task(other)
        self._write_video(path, 5)
        self._read_files_again()
        self.workspace.select_task(first)
        video: VideoInfo | None = self._open_items()[path].video
        assert video is not None
        assert video.frame_count == 5
        assert self.workspace.current_key == FrameKey(path, 4)

    def test_export_leaves_out_replaced_pictures_and_tells_so(self, tmp_path: Path) -> None:
        self._infer_all()
        self._write_picture(self.directory / "0.png", 96)
        self._read_files_again()
        assert self.workspace.exports.plan(MediaKind.IMAGE).picture_count == self.PICTURE_COUNT - 1
        listed: dict[FrameKey, frozenset[int]] = {FrameKey(path): frozenset({0}) for path in self._open_items()}
        output: Path = tmp_path / "out"
        output.mkdir()
        _ = self.workspace.exports.start(
            ExportRequest(ExportOptions(ExportFormat.CSV, output), MediaKind.IMAGE, listed_indices=listed)
        )
        self.scheduler.run_until(lambda: not self.workspace.exports.is_exporting)
        message: str = self.workspace.notifier.status_message
        assert "1 left out as their files changed after they were inferred" in message
        written: str = "".join(path.read_text() for path in output.rglob("*.csv"))
        assert "1.png" in written
        assert "0.png" not in written

    def test_export_of_only_replaced_pictures_tells_to_infer_them_again(self) -> None:
        self._infer_all()
        for path in self._open_items():
            self._write_picture(path, 96)
        self._read_files_again()
        assert "changed after they were inferred" in self.workspace.exports.plan(MediaKind.IMAGE).issue

    def test_statistics_leave_out_replaced_pictures(self) -> None:
        self._infer_all()
        self._write_picture(self.directory / "0.png", 96)
        self._read_files_again()
        snapshot: AnalysisSnapshot | None = self.workspace.read_model.analysis_snapshot()
        assert snapshot is not None
        assert {key.path.name for key in snapshot.shown} == {"1.png", "2.png"}
        assert snapshot.picture_count == self.PICTURE_COUNT
