from pathlib import Path
from unittest.mock import MagicMock

from manual_task_scheduler import ManualTaskScheduler

from ovir_gui.export import ExportFormat, ExportOptions
from ovir_gui.inference import ModelProfile
from ovir_gui.media import MediaKind
from ovir_gui.results import RecognitionTask
from ovir_gui.results.in_memory import ResultLibrary
from ovir_gui.workspace.exporting.coordinator import ExportCoordinator
from ovir_gui.workspace.exporting.request import ExportRequest
from ovir_gui.workspace.messages.status_notifier import StatusNotifier


class TestExportActivity:
    """
    What an export writes is told apart from what the inference worker does meanwhile.
    """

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
        exports.write(profile, request, lambda: None)
        assert exports.is_exporting
        assert exports.activity_message.startswith("Writing ")
        assert notifier.activity_message == "Inferring first.png ..."

        scheduler.run_blocking_work()
        assert not exports.is_exporting
        assert exports.activity_message == ""
        assert notifier.activity_message == "Inferring first.png ..."
