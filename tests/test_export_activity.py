from pathlib import Path
from unittest.mock import MagicMock

import pytest
from manual_task_scheduler import ManualTaskScheduler

from ovir_gui.export import (
    ExportCancelled,
    ExportFailed,
    ExportFormat,
    ExportOptions,
    ExportProgress,
    ExportReport,
    ExportStep,
    ResultExporter,
)
from ovir_gui.inference import ModelProfile
from ovir_gui.media import MediaKind
from ovir_gui.result_library import ResultLibrary
from ovir_gui.results import RecognitionTask
from ovir_gui.workspace.exporting.activity import ExportActivity
from ovir_gui.workspace.exporting.coordinator import ExportCoordinator
from ovir_gui.workspace.exporting.request import ExportRequest
from ovir_gui.workspace.messages.status_notifier import StatusNotifier


class TestExportActivity:
    """
    What an export writes is told apart from what the inference worker does meanwhile, followed step by step and
    cancellable.
    """

    PROFILE: ModelProfile = ModelProfile(
        task=RecognitionTask.DETECTION,
        backend="owl_vit",
        model_name="base",
        weights_path="owl",
        device="auto",
        precision="fp32",
        options=(),
    )

    def test_export_leaves_the_activity_of_inference_alone(self, tmp_path: Path) -> None:
        profile: ModelProfile = ModelProfile(
            task=RecognitionTask.DETECTION,
            backend="owl_vit",
            model_name="base",
            weights_path="owl",
            device="auto",
            precision="fp32",
            options=(),
        )
        library: ResultLibrary = ResultLibrary()
        _ = library.add(profile)
        notifier: StatusNotifier = StatusNotifier()
        notifier.show_activity("Inferring first.png ...")
        scheduler: ManualTaskScheduler = ManualTaskScheduler()
        read_model: MagicMock = MagicMock()
        read_model.recognized_keys.return_value = ()
        workbench: MagicMock = MagicMock()
        workbench.class_names = ()
        exports: ExportCoordinator = ExportCoordinator(
            scheduler=scheduler,
            notifier=notifier,
            working=MagicMock(),
            library=library,
            read_model=read_model,
            review=MagicMock(),
            workbench=workbench,
            current_profile=lambda: profile,
            is_busy=lambda: False,
            resume_background=lambda: None,
        )
        request: ExportRequest = ExportRequest(ExportOptions(ExportFormat.CSV, tmp_path), MediaKind.VIDEO)
        exports.write(profile, request, lambda failure: None)
        assert exports.is_exporting
        activity: ExportActivity | None = exports.activity
        assert activity is not None
        assert activity.media_kind is MediaKind.VIDEO
        assert notifier.activity_message == "Inferring first.png ..."

        scheduler.run_blocking_work()
        assert not exports.is_exporting
        assert exports.activity is None
        assert notifier.activity_message == "Inferring first.png ..."

    def test_cancel_is_shown_until_the_export_stopped_and_reports_the_removed_files(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def cancelled_write(
            exporter: ResultExporter,
            items: object,
            task: object,
            options: object,
            class_names: object,
            progress: ExportProgress,
        ) -> ExportReport:
            assert progress.is_cancelled
            raise ExportCancelled(removed_count=3, replaced_count=1)

        monkeypatch.setattr(ResultExporter, "write", cancelled_write)
        notifier: StatusNotifier = StatusNotifier()
        scheduler: ManualTaskScheduler = ManualTaskScheduler()
        exports: ExportCoordinator = self._coordinator(scheduler, notifier)
        exports.write(
            self.PROFILE,
            ExportRequest(ExportOptions(ExportFormat.CSV, tmp_path), MediaKind.IMAGE, listed_indices={}),
            lambda failure: None,
        )
        exports.cancel()
        activity: ExportActivity | None = exports.activity
        assert activity is not None and activity.is_cancelling

        scheduler.run_blocking_work()
        assert exports.activity is None
        assert notifier.status_message == (
            "Export cancelled; removed the 3 files it had written; 1 file it had already replaced cannot be restored."
        )

    def test_failure_tells_how_many_earlier_files_were_replaced(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def failed_write(exporter: ResultExporter, *arguments: object) -> ExportReport:
            raise ExportFailed("No space left on device", replaced_count=2)

        monkeypatch.setattr(ResultExporter, "write", failed_write)
        observer: MagicMock = MagicMock()
        notifier: StatusNotifier = StatusNotifier()
        notifier.add_observer(observer)
        scheduler: ManualTaskScheduler = ManualTaskScheduler()
        self._coordinator(scheduler, notifier).write(
            self.PROFILE,
            ExportRequest(ExportOptions(ExportFormat.CSV, tmp_path), MediaKind.IMAGE, listed_indices={}),
            lambda failure: None,
        )
        scheduler.run_blocking_work()
        [call] = observer.on_notice.call_args_list
        assert call.args[0].message == (
            "No space left on device\n2 files of an earlier export had already been replaced and cannot be restored."
        )

    def test_steps_reach_the_views_while_writing(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        seen: list[ExportStep] = []

        def counted_write(
            exporter: ResultExporter,
            items: object,
            task: object,
            options: object,
            class_names: object,
            progress: ExportProgress,
        ) -> ExportReport:
            progress.begin("Drawing", 2)
            activity: ExportActivity | None = exports.activity
            assert activity is not None
            seen.append(activity.step)
            raise ValueError("stop")

        monkeypatch.setattr(ResultExporter, "write", counted_write)
        scheduler: ManualTaskScheduler = ManualTaskScheduler()
        exports: ExportCoordinator = self._coordinator(scheduler, StatusNotifier())
        exports.write(
            self.PROFILE,
            ExportRequest(ExportOptions(ExportFormat.CSV, tmp_path), MediaKind.IMAGE, listed_indices={}),
            lambda failure: None,
        )
        scheduler.run_blocking_work()
        assert seen == [ExportStep("Drawing", 0, 2)]

    @classmethod
    def _coordinator(cls, scheduler: ManualTaskScheduler, notifier: StatusNotifier) -> ExportCoordinator:
        library: ResultLibrary = ResultLibrary()
        _ = library.add(cls.PROFILE)
        read_model: MagicMock = MagicMock()
        read_model.recognized_keys.return_value = ()
        workbench: MagicMock = MagicMock()
        workbench.class_names = ()
        return ExportCoordinator(
            scheduler=scheduler,
            notifier=notifier,
            working=MagicMock(),
            library=library,
            read_model=read_model,
            review=MagicMock(),
            workbench=workbench,
            current_profile=lambda: cls.PROFILE,
            is_busy=lambda: False,
            resume_background=lambda: None,
        )
