import csv
import io
import itertools
import json
import tempfile
import threading
import time
from collections.abc import Callable, Generator, Sequence
from pathlib import Path

import cv2
import numpy as np
import pytest
from fake_recognizer_session import FakeRecognizerSession
from held_recognizer_session import HeldRecognizerSession

from ovir_gui.batch import BatchError, BatchRunner, CallingThreadScheduler
from ovir_gui.cli import CommandLine, LaunchOptions, RunCommandLine, RunOptions
from ovir_gui.export import ExportFormat, ExportProgress, ExportReport
from ovir_gui.inference import ComputeDevice, DeviceAvailability, ModelHubAccount, ModelSelector, PresetCatalog
from ovir_gui.media import FrameKey, InferenceMode, LoadedPicture, MediaKind, PictureLoader
from ovir_gui.results import RecognitionTask
from ovir_gui.review import ClassThresholds
from ovir_gui.storage import ClassSet, ResultsSnapshot, ResultsStore, Session, SessionMedia, SessionTaskSettings
from ovir_gui.vocabulary import ClassDefinition
from ovir_gui.workspace import ExportPlan, ScheduledCall, Workspace, WorkspaceStores
from ovir_gui.workspace.assembly.builder import WorkspaceBuilder

FRAME_COUNT = 12
FRAME_STEP = 4


class TestRunCommandLine:
    """``ovir-gui run`` is parsed apart from the GUI's arguments, and its listed values follow their types."""

    def test_arguments_without_run_still_start_the_gui(self, tmp_path: Path) -> None:
        options: LaunchOptions | RunOptions = CommandLine().parse([str(tmp_path), "--no-browser"], {})
        assert isinstance(options, LaunchOptions)
        assert options.paths == (tmp_path,)

    def test_run_arguments_are_read(self, tmp_path: Path) -> None:
        options: LaunchOptions | RunOptions = CommandLine().parse(
            [
                "run",
                str(tmp_path),
                "--task",
                "detection",
                "--preset",
                "owl_vit/v2_base_patch16",
                "--classes",
                "cat, dog,,",
                "--export",
                "coco",
                "--frame-step",
                "5",
                "--out",
                str(tmp_path / "out"),
                "--data-dir",
                str(tmp_path / "data"),
                "--no-confidence",
                "--min-confidence",
                "0.25",
            ],
            {},
        )
        assert options == RunOptions(
            paths=(tmp_path.resolve(),),
            output_directory=(tmp_path / "out").resolve(),
            data_directory=(tmp_path / "data").resolve(),
            export_format="coco",
            task="detection",
            preset=("owl_vit", "v2_base_patch16"),
            class_names=("cat", "dog"),
            frame_step=5,
            minimum_confidence=0.25,
            is_confidence_included=False,
        )

    @pytest.mark.parametrize(
        "arguments",
        [
            ["missing.png", "--out", "out"],
            ["{media}", "--out", "out", "--preset", "owl_vit"],
            ["{media}", "--out", "out", "--frame-step", "0"],
            ["{media}", "--out", "out", "--min-confidence", "1.5"],
            ["{media}", "--out", "out", "--min-confidence", "high"],
            ["{media}", "--out", "out", "--classes", "cat", "--class-set", "animals"],
            ["{media}", "--out", "out", "--class-set", "animals", "--no-saved-settings"],
            ["{media}"],
        ],
    )
    def test_wrong_arguments_are_refused(self, tmp_path: Path, arguments: list[str]) -> None:
        with pytest.raises(SystemExit):
            _ = CommandLine().parse(["run", *(argument.format(media=tmp_path) for argument in arguments)], {})

    def test_listed_values_follow_their_types(self) -> None:
        assert set(RunCommandLine.TASKS) == {task.value for task in RecognitionTask}
        assert set(RunCommandLine.DEVICES) == {device.value for device in ComputeDevice}
        listed: dict[str, frozenset[RecognitionTask]] = {
            name: frozenset(RecognitionTask) if tasks == "every task" else self._tasks_of(tasks)
            for tasks, names in RunCommandLine.EXPORT_FORMATS_BY_TASKS.items()
            for name in names
        }
        assert listed == {export_format.value: export_format.tasks for export_format in ExportFormat}

    @staticmethod
    def _tasks_of(text: str) -> frozenset[RecognitionTask]:
        return frozenset(RecognitionTask(name.strip()) for name in text.split(","))


class TestBatchRun:
    """
    A batch run recognizes the given media with a fake recognizer and exports them, reusing the settings the GUI saved
    without writing its data directory.
    """

    @pytest.fixture
    def media_directory(self, tmp_path: Path) -> Path:
        directory: Path = tmp_path / "media"
        directory.mkdir()
        _ = cv2.imwrite(str(directory / "a_first.png"), np.full((48, 64, 3), 40, dtype=np.uint8))
        _ = cv2.imwrite(str(directory / "b_second.png"), np.full((40, 80, 3), 90, dtype=np.uint8))
        writer: cv2.VideoWriter = cv2.VideoWriter(
            str(directory / "c_clip.mp4"), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (64, 48)
        )
        for index in range(FRAME_COUNT):
            writer.write(np.full((48, 64, 3), index * 10, dtype=np.uint8))
        writer.release()
        return directory

    def test_images_and_videos_are_recognized_and_exported(self, tmp_path: Path, media_directory: Path) -> None:
        output: Path = tmp_path / "out"
        stream: io.StringIO = io.StringIO()
        reports: tuple[ExportReport, ...] = self._run(
            tmp_path,
            [
                str(media_directory),
                *("--task", "detection", "--classes", "cat,dog", "--export", "coco"),
                *("--frame-step", str(FRAME_STEP), "--out", str(output)),
            ],
            stream,
        )
        assert [report.output_directory for report in reports] == [output / "images", output / "videos"]
        images: dict[str, list[dict[str, object]]] = json.loads((output / "images" / "annotations.json").read_text())
        assert [category["name"] for category in images["categories"]] == ["cat", "dog"]
        assert len(images["images"]) == 2
        assert images["annotations"]
        assert reports[1].picture_count == FRAME_COUNT // FRAME_STEP
        assert (output / "videos" / "annotations.json").is_file()
        assert "Done in" in stream.getvalue()

    def test_settings_saved_by_the_gui_are_reused_and_left_unchanged(
        self, tmp_path: Path, media_directory: Path
    ) -> None:
        data_directory: Path = tmp_path / "data"
        stores: WorkspaceStores = WorkspaceStores.in_directory(data_directory)
        gui_media: SessionMedia = SessionMedia(paths=(media_directory / "b_second.png",))
        stores.session_store.save(
            Session(
                media={RecognitionTask.DETECTION: gui_media},
                task=RecognitionTask.DETECTION,
                task_settings={
                    RecognitionTask.DETECTION: SessionTaskSettings(FRAME_STEP, InferenceMode.SHOWN, True),
                },
            )
        )
        stores.class_list_store.save(
            RecognitionTask.DETECTION, ClassSet((ClassDefinition.named("cat"), ClassDefinition.named("dog")))
        )
        stores.class_threshold_store.save({RecognitionTask.DETECTION: ClassThresholds(0.8)})
        before: dict[Path, bytes] = self._files_of(data_directory)
        output: Path = tmp_path / "out"
        reports: tuple[ExportReport, ...] = self._run(
            tmp_path, [str(media_directory / "a_first.png"), str(media_directory / "c_clip.mp4"), "--out", str(output)]
        )
        assert sum(report.picture_count for report in reports) == 1 + FRAME_COUNT // FRAME_STEP
        rows: list[dict[str, str]] = self._rows_of(output / "images" / "results.csv")
        assert [(row["class"], row["confidence"]) for row in rows] == [("cat", "0.900000")]
        assert self._files_of(data_directory) == before

    def test_minimum_confidence_replaces_the_minimums_of_the_gui(self, tmp_path: Path, media_directory: Path) -> None:
        stores: WorkspaceStores = WorkspaceStores.in_directory(tmp_path / "data")
        stores.class_threshold_store.save({RecognitionTask.DETECTION: ClassThresholds(0.0, {"cat": 0.95})})
        output: Path = tmp_path / "out"
        _ = self._run(
            tmp_path,
            [
                str(media_directory / "a_first.png"),
                *("--task", "detection", "--classes", "cat,dog", "--min-confidence", "0.8", "--out", str(output)),
            ],
        )
        assert [(row["class"], row["confidence"]) for row in self._rows_of(output / "results.csv")] == [
            ("cat", "0.900000")
        ]

    def test_default_settings_are_used_when_asked(self, tmp_path: Path, media_directory: Path) -> None:
        stores: WorkspaceStores = WorkspaceStores.in_directory(tmp_path / "data")
        stores.class_threshold_store.save({RecognitionTask.DETECTION: ClassThresholds(0.8)})
        output: Path = tmp_path / "out"
        _ = self._run(
            tmp_path,
            [
                str(media_directory / "a_first.png"),
                *("--task", "detection", "--classes", "cat,dog", "--no-saved-settings", "--out", str(output)),
            ],
        )
        assert {row["class"] for row in self._rows_of(output / "results.csv")} == {"cat", "dog"}

    def test_classes_are_read_from_a_class_list_file(self, tmp_path: Path, media_directory: Path) -> None:
        class_file: Path = tmp_path / "classes.txt"
        _ = class_file.write_text("indoor: room, hall\noutdoor\n", "utf-8")
        output: Path = tmp_path / "out"
        _ = self._run(
            tmp_path,
            [
                str(media_directory / "a_first.png"),
                *("--task", "classification", "--classes-file", str(class_file)),
                *("--export", "class_columns_csv", "--out", str(output)),
            ],
        )
        [table] = list(output.glob("*.csv"))
        with table.open(encoding="utf-8", newline="") as table_file:
            header: list[str] = next(csv.reader(table_file))
        assert {"indoor", "outdoor"} <= set(header)

    @pytest.mark.parametrize(
        ("arguments", "message"),
        [
            (["--task", "classification", "--classes", "cat", "--export", "coco"], "cannot hold classification"),
            (["--task", "detection", "--preset", "owl_vit/missing", "--classes", "cat"], "has no preset missing"),
            (["--task", "detection", "--preset", "missing/name", "--classes", "cat"], "No detection model family"),
            (["--task", "detection", "--class-set", "missing"], "Cannot use the classes"),
        ],
    )
    def test_failures_are_reported(
        self, tmp_path: Path, media_directory: Path, arguments: list[str], message: str
    ) -> None:
        with pytest.raises(BatchError, match=message):
            _ = self._run(tmp_path, [str(media_directory), *arguments, "--out", str(tmp_path / "out")])
        assert not (tmp_path / "out").exists()

    def test_pictures_the_model_fails_on_are_listed_after_exporting_the_others(
        self, tmp_path: Path, media_directory: Path
    ) -> None:
        session: HeldRecognizerSession = HeldRecognizerSession()
        session.failing_names["a_first.png"] = RuntimeError("shapes do not match")
        output: Path = tmp_path / "out"
        with pytest.raises(BatchError, match=r"a_first\.png: RuntimeError: shapes do not match"):
            _ = self._run(tmp_path, [*self._image_arguments(media_directory), "--out", str(output)], session=session)
        assert {Path(row["media"]).name for row in self._rows_of(output / "results.csv")} == {"b_second.png"}

    def test_unreadable_files_are_listed_after_exporting_the_others(
        self, tmp_path: Path, media_directory: Path
    ) -> None:
        _ = (media_directory / "d_broken.jpg").write_bytes(b"not an image")
        _ = (media_directory / "e_broken.mp4").write_bytes(b"not a video")
        output: Path = tmp_path / "out"
        with pytest.raises(BatchError) as raised:
            _ = self._run(
                tmp_path,
                [str(media_directory), "--task", "detection", "--classes", "cat,dog", "--out", str(output)],
            )
        assert "d_broken.jpg" in str(raised.value)
        assert "e_broken.mp4" in str(raised.value)
        assert len({row["media"] for row in self._rows_of(output / "images" / "results.csv")}) == 2

    def test_output_folder_does_not_depend_on_what_was_recognized(self, tmp_path: Path, media_directory: Path) -> None:
        session: HeldRecognizerSession = HeldRecognizerSession()
        session.failing_names["c_clip.mp4"] = RuntimeError("broken")
        output: Path = tmp_path / "out"
        with pytest.raises(BatchError, match="Not every picture was recognized"):
            _ = self._run(
                tmp_path,
                [str(media_directory), "--task", "detection", "--classes", "cat,dog", "--out", str(output)],
                session=session,
            )
        assert (output / "images" / "results.csv").is_file()
        assert not (output / "results.csv").exists()

    def test_failed_save_of_the_temporary_results_is_no_failure(
        self, tmp_path: Path, media_directory: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def full(store: ResultsStore, snapshot: ResultsSnapshot) -> None:
            raise OSError("No space left on device")

        monkeypatch.setattr(ResultsStore, "write", full)
        monkeypatch.setattr(WorkspaceBuilder, "SAVE_DELAY_SECONDS", 0.0)
        [report] = self._run(tmp_path, [*self._image_arguments(media_directory), "--out", str(tmp_path / "out")])
        assert report.picture_count == 2

    def test_unreadable_classes_are_refused_unless_others_are_given(
        self, tmp_path: Path, media_directory: Path
    ) -> None:
        saved: Path = tmp_path / "data" / "last_classes_detection.ovirset"
        saved.parent.mkdir()
        _ = saved.write_bytes(b"not an archive")
        arguments: list[str] = [str(media_directory / "a_first.png"), "--task", "detection"]
        with pytest.raises(BatchError, match="cannot be read"):
            _ = self._run(tmp_path, [*arguments, "--out", str(tmp_path / "out")])
        _ = self._run(tmp_path, [*arguments, "--classes", "cat,dog", "--out", str(tmp_path / "out")])
        assert saved.read_bytes() == b"not an archive"

    def test_hugging_face_account_is_asked_by_default(self, tmp_path: Path) -> None:
        options: LaunchOptions | RunOptions = CommandLine().parse(["run", str(tmp_path), "--out", "out"], {})
        assert isinstance(options, RunOptions)
        assert isinstance(BatchRunner(options)._session._model_hub_account, ModelHubAccount)

    def test_recognition_stopped_halfway_exports_what_was_recognized(
        self, tmp_path: Path, media_directory: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for index in range(4):
            _ = cv2.imwrite(str(media_directory / f"d_{index}.png"), np.full((40, 80, 3), 90, dtype=np.uint8))
        original_load: Callable[[PictureLoader, Sequence[FrameKey]], Generator[LoadedPicture]] = PictureLoader.load

        def failing_load(loader: PictureLoader, keys: Sequence[FrameKey]) -> Generator[LoadedPicture]:
            yield from itertools.islice(original_load(loader, keys), 4)
            raise OSError("the disk went away")

        monkeypatch.setattr(PictureLoader, "load", failing_load)
        output: Path = tmp_path / "out"
        with pytest.raises(BatchError, match="Infer All failed") as raised:
            _ = self._run(tmp_path, [*self._image_arguments(media_directory), "--out", str(output)])
        assert "OSError: the disk went away" in str(raised.value)
        assert {Path(row["media"]).name for row in self._rows_of(output / "results.csv")} == {
            "a_first.png",
            "b_second.png",
            "d_0.png",
            "d_1.png",
        }

    def test_nothing_is_exported_when_the_model_fails_on_every_picture(
        self, tmp_path: Path, media_directory: Path
    ) -> None:
        session: HeldRecognizerSession = HeldRecognizerSession()
        session.memory_limit = 0
        with pytest.raises(BatchError, match=r"The model failed on 2 pictures:\n  a_first"):
            _ = self._run(
                tmp_path, [*self._image_arguments(media_directory), "--out", str(tmp_path / "out")], session=session
            )
        assert not (tmp_path / "out").exists()

    @pytest.mark.parametrize("blocked", ["out", "out/images", "out/videos"])
    def test_output_that_cannot_be_written_is_refused_before_recognizing(
        self, tmp_path: Path, media_directory: Path, run_directories: Path, blocked: str
    ) -> None:
        obstacle: Path = tmp_path / blocked
        obstacle.parent.mkdir(exist_ok=True)
        _ = obstacle.write_text("a file, not a folder", "utf-8")
        session: HeldRecognizerSession = HeldRecognizerSession()
        with pytest.raises(BatchError, match="Cannot write to the output folder"):
            _ = self._run(
                tmp_path,
                [
                    str(media_directory),
                    *("--task", "detection", "--classes", "cat,dog", "--out", str(tmp_path / "out")),
                ],
                session=session,
            )
        assert session.batch_sizes == []
        assert obstacle.read_text("utf-8") == "a file, not a folder"
        assert list(run_directories.iterdir()) == []

    def test_results_are_kept_for_the_gui_when_an_export_fails(
        self, tmp_path: Path, media_directory: Path, run_directories: Path
    ) -> None:
        output: Path = tmp_path / "out"
        (output / "images" / "results.csv").mkdir(parents=True)
        with pytest.raises(BatchError, match="The images were not exported") as raised:
            _ = self._run(
                tmp_path,
                [
                    str(media_directory),
                    *("--task", "detection", "--classes", "cat,dog", "--min-confidence", "0.8"),
                    *("--frame-step", str(FRAME_STEP), "--out", str(output)),
                ],
            )
        assert self._rows_of(output / "videos" / "results.csv")
        [kept] = list(run_directories.iterdir())
        assert f'ovir-gui --data-dir "{kept}"' in str(raised.value)
        scheduler: CallingThreadScheduler = CallingThreadScheduler()
        workspace: Workspace = Workspace(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(kept),
            scheduler,
            FakeRecognizerSession(),
        )
        try:
            workspace.media_list.restore_session()
            scheduler.run_until(lambda: len(workspace.media) == 3)
            assert {item.path.name for item in workspace.media} == {"a_first.png", "b_second.png", "c_clip.mp4"}
            plan: ExportPlan = workspace.exports.plan(MediaKind.IMAGE)
            assert (plan.picture_count, plan.pending_count, plan.issue) == (2, 0, "")
            assert workspace.exports.plan(MediaKind.VIDEO).picture_count == FRAME_COUNT // FRAME_STEP
            assert workspace.review.class_thresholds == ClassThresholds(0.8)
        finally:
            workspace.stop()
            _ = workspace.wait_until_stopped(10.0)
            scheduler.close()

    def test_interrupted_export_stops_and_removes_what_it_wrote(
        self, tmp_path: Path, media_directory: Path, run_directories: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        writing: threading.Event = threading.Event()
        outcomes: list[bool] = []

        def write_until_cancelled(progress: ExportProgress, title: str, total_count: int | None) -> None:
            writing.set()
            deadline: float = time.monotonic() + 10.0
            while not progress.is_cancelled and time.monotonic() < deadline:
                time.sleep(0.005)
            outcomes.append(progress.is_cancelled)
            progress.check()

        run_until: Callable[[CallingThreadScheduler, Callable[[], bool]], None] = CallingThreadScheduler.run_until

        def interrupted(scheduler: CallingThreadScheduler, is_reached: Callable[[], bool]) -> None:
            run_until(scheduler, lambda: writing.is_set() or is_reached())
            if writing.is_set():
                raise KeyboardInterrupt

        monkeypatch.setattr(ExportProgress, "begin", write_until_cancelled)
        monkeypatch.setattr(CallingThreadScheduler, "run_until", interrupted)
        output: Path = tmp_path / "out"
        with pytest.raises(KeyboardInterrupt):
            _ = self._run(tmp_path, [*self._image_arguments(media_directory), "--out", str(output)])
        assert outcomes == [True]
        assert not output.exists()
        assert list(run_directories.iterdir()) == []

    def test_data_directory_of_a_finished_run_is_deleted(
        self, tmp_path: Path, media_directory: Path, run_directories: Path
    ) -> None:
        _ = self._run(tmp_path, [*self._image_arguments(media_directory), "--out", str(tmp_path / "out")])
        assert list(run_directories.iterdir()) == []

    @pytest.fixture
    def run_directories(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        directory: Path = tmp_path / "temporary"
        directory.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(directory))
        return directory

    @staticmethod
    def _image_arguments(media_directory: Path) -> list[str]:
        images: list[str] = [str(path) for path in sorted(media_directory.glob("*.png"))]
        return [*images, "--task", "detection", "--classes", "cat,dog"]

    @staticmethod
    def _run(
        tmp_path: Path,
        arguments: list[str],
        stream: io.StringIO | None = None,
        session: FakeRecognizerSession | None = None,
    ) -> tuple[ExportReport, ...]:
        options: LaunchOptions | RunOptions = CommandLine().parse(
            ["run", *arguments, "--data-dir", str(tmp_path / "data")], {}
        )
        assert isinstance(options, RunOptions)
        return BatchRunner(options, session or FakeRecognizerSession(), stream or io.StringIO()).run()

    @staticmethod
    def _rows_of(path: Path) -> list[dict[str, str]]:
        with path.open(encoding="utf-8-sig", newline="") as table_file:
            return list(csv.DictReader(table_file))

    @staticmethod
    def _files_of(directory: Path) -> dict[Path, bytes]:
        return {path: path.read_bytes() for path in sorted(directory.rglob("*")) if path.is_file()}


class TestCallingThreadScheduler:
    """Callbacks run on the waiting thread: dispatched ones, delayed ones when due and not cancelled, and reports."""

    def test_callbacks_run_on_the_waiting_thread(self) -> None:
        scheduler: CallingThreadScheduler = CallingThreadScheduler()
        ran: list[str] = []
        threads: set[threading.Thread] = set()
        try:
            _ = scheduler.call_later(0.02, lambda: ran.append("late"))
            cancelled: ScheduledCall = scheduler.call_later(0.0, lambda: ran.append("cancelled"))
            _ = scheduler.call_later(0.0, lambda: ran.append("soon"))
            cancelled.cancel()
            scheduler.run_blocking(
                lambda: 2 + 3,
                lambda value: (ran.append(f"done {value}"), threads.add(threading.current_thread())),
                lambda error: ran.append(f"failed {error}"),
            )
            scheduler.run_blocking(
                self._fail, lambda value: ran.append(f"done {value}"), lambda error: ran.append(f"failed {error}")
            )
            scheduler.run_until(lambda: len(ran) == 4)
        finally:
            scheduler.close()
        assert ran[0] == "soon"
        assert set(ran) == {"soon", "late", "done 5", "failed broken"}
        assert threads == {threading.current_thread()}

    @staticmethod
    def _fail() -> int:
        raise OSError("broken")
