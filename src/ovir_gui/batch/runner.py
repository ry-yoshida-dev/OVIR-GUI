import shutil
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from threading import Event
from typing import ClassVar, TextIO

from ..cli import RunOptions
from ..export import ExportFormat, ExportOptions, ExportReport
from ..inference import (
    ComputeDevice,
    DeviceAvailability,
    ModelHubAccount,
    ModelProfile,
    ModelSelector,
    PresetCatalog,
    RecognizerSession,
)
from ..media import FrameKey, InferenceMode, MediaKind
from ..result_library import ResultCatalog, StoredResult
from ..results import RecognitionTask
from ..review import ClassThresholds
from ..storage import ClassSet, ClassSetStore
from ..vocabulary import ClassDefinition
from ..wording import CountedNoun
from ..workspace import (
    ActionReply,
    ActionStatus,
    ClassFile,
    ClassWorkbench,
    ExportRequest,
    OpenedMedia,
    Workspace,
    WorkspaceStores,
)
from .calling_thread_scheduler import CallingThreadScheduler
from .error import BatchError
from .output_folder_checker import OutputFolderChecker
from .progress_reporter import ProgressReporter
from .settings_copier import SettingsCopier


class BatchRunner:
    """
    Recognizes media and exports the results through a ``Workspace`` without the web server, for ``ovir-gui run``.

    The run works in a data directory of its own, into which the settings the GUI saved are copied first. It is deleted
    at the end, unless an export failed: then it is kept with the results, so the GUI can open and export them. Options
    of the command line replace the copied settings, so a run reproduces what the GUI would recognize with the same
    choices, and the GUI's data directory, with its open media, results and session, is never written. Every picture of
    the given media is recognized with the chosen model, and every finding the review keeps (its minimums, or the one
    minimum of the command line, and duplicate suppression) is exported.
    """

    WORKER_STOP_SECONDS: ClassVar[float] = 10.0

    def __init__(
        self, options: RunOptions, session: RecognizerSession | None = None, stream: TextIO = sys.stderr
    ) -> None:
        """
        Prepare a run.

        Parameters
        ----------
        options : RunOptions
            What to recognize and export.
        session : RecognizerSession | None, optional
            Session loading the models; by default a new one asking the Hugging Face account of this computer.
        stream : TextIO, optional
            Where progress and the summary are printed.
        """
        self._options: RunOptions = options
        self._session: RecognizerSession = session or RecognizerSession(ModelHubAccount())
        self._stream: TextIO = stream
        self._is_run_kept: bool = False
        self._unread_classes: dict[RecognitionTask, str] = {}
        self._unopened: tuple[str, ...] = ()
        self._output_directories: dict[MediaKind, Path] = {}

    def run(self) -> tuple[ExportReport, ...]:
        """
        Recognize the media and export the results.

        Returns
        -------
        tuple[ExportReport, ...]
            One report per exported media kind: images, videos or both.

        Raises
        ------
        BatchError
            If an option does not fit the others, the output folder cannot be written, nothing can be recognized, or
            recognition or export fails. When some files could not be read, or the model failed on some pictures only or
            stopped the recognition halfway, the others are exported first. When an export fails, the other media kind
            is exported all the same and the message names the data directory kept with the results.
        """
        self._is_run_kept = False
        self._unread_classes = {}
        run_directory: Path = Path(tempfile.mkdtemp(prefix="ovir-gui-run-"))
        try:
            return self._run_in(run_directory)
        finally:
            if not self._is_run_kept:
                shutil.rmtree(run_directory, ignore_errors=True)

    def _run_in(self, run_directory: Path) -> tuple[ExportReport, ...]:
        started_time: float = time.monotonic()
        stores: WorkspaceStores = WorkspaceStores.in_directory(run_directory)
        self._print(self._copy_settings(stores))
        self._print("Probing devices and model presets ...")
        model_selector: ModelSelector = ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect())
        scheduler: CallingThreadScheduler = CallingThreadScheduler()
        export_failures: list[str] = []
        try:
            workspace: Workspace = Workspace(model_selector, stores, scheduler, self._session)
            reporter: ProgressReporter = ProgressReporter(workspace.notifier, lambda: workspace.progress, self._print)
            workspace.notifier.add_observer(reporter)
            try:
                export_format: ExportFormat = self._configure(workspace)
                self._open(workspace, scheduler)
                self._require_writable_output()
                failure: str | None = self._recognize(workspace, scheduler)
                reports: tuple[ExportReport, ...] = self._export(workspace, scheduler, export_format, export_failures)
                if export_failures:
                    export_failures.append(self._keep_results(workspace, reporter, run_directory))
            finally:
                workspace.stop()
                _ = workspace.wait_until_stopped(self.WORKER_STOP_SECONDS)
        finally:
            scheduler.close()
        if reports:
            self._print_summary(reports, time.monotonic() - started_time)
        if export_failures:
            unrecognized: list[str] = [] if failure is None else [f"Not every picture was recognized. {failure}"]
            raise BatchError("\n".join([*export_failures, *unrecognized]))
        if failure is not None:
            raise BatchError(f"Not every picture was recognized; the others were exported. {failure}")
        return reports

    def _print_summary(self, reports: tuple[ExportReport, ...], seconds: float) -> None:
        finding_count: int = sum(report.finding_count for report in reports)
        picture_count: int = sum(report.picture_count for report in reports)
        self._print(
            f"Done in {seconds:.1f} s: {CountedNoun('picture').format_count(picture_count)}, "
            + f"{CountedNoun('finding').format_count(finding_count)} exported to "
            + ", ".join(str(report.output_directory) for report in reports)
        )

    def _keep_results(self, workspace: Workspace, reporter: ProgressReporter, run_directory: Path) -> str:
        """Save the results in the data directory of the run and keep it; returns how to export them from there."""
        self._is_run_kept = True
        error_count: int = len(reporter.errors)
        workspace.save_now()
        advice: str = (
            f"The results are kept in {run_directory}, a temporary folder. To export them without recognizing again, "
            + f'open them in the GUI: ovir-gui --data-dir "{run_directory}"'
        )
        unsaved: str = "".join(f"\n{error.title}: {error.message}" for error in reporter.errors[error_count:])
        return f"{advice}\nNot everything could be kept:{unsaved}" if unsaved else advice

    def _copy_settings(self, stores: WorkspaceStores) -> str:
        source: Path = self._options.data_directory
        if not self._options.is_saved_settings_used:
            return "Settings: defaults, as asked."
        if not source.is_dir():
            return f"Settings: defaults, as {source} holds no saved settings."
        try:
            self._unread_classes = SettingsCopier(WorkspaceStores.in_directory(source), stores).copy()
        except OSError as error:
            raise BatchError(f"Cannot copy the settings saved in {source}: {error}") from error
        return f"Settings: saved by the GUI in {source}."

    def _configure(self, workspace: Workspace) -> ExportFormat:
        task: RecognitionTask = workspace.task if self._options.task is None else RecognitionTask(self._options.task)
        try:
            workspace.select_task(task)
        except ValueError as error:
            raise BatchError(str(error)) from error
        workspace.set_inference(InferenceMode.ALL, False)
        export_format: ExportFormat = self._export_format_of(task)
        if self._options.preset is not None:
            self._select_preset(workspace, task, *self._options.preset)
        if self._options.device is not None:
            self._select_model(
                workspace,
                lambda: workspace.models.select_model(
                    replace(workspace.models.setup, device=ComputeDevice(self._options.device))
                ),
            )
        self._apply_classes(workspace)
        if self._options.frame_step is not None:
            workspace.set_sampling(self._options.frame_step)
        if self._options.minimum_confidence is not None:
            workspace.review.set_class_thresholds(ClassThresholds(self._options.minimum_confidence))
        profile: ModelProfile = workspace.models.current_model().profile()
        class_names: str = ", ".join(workspace.class_names) or "none"
        self._print(
            f"Task: {task.value}; model: {profile.label} ({profile.options_text}); classes: {class_names}; "
            + f"video frame step: {workspace.sampling.frame_step}; export: {export_format.label}"
        )
        return export_format

    def _export_format_of(self, task: RecognitionTask) -> ExportFormat:
        export_format: ExportFormat = ExportFormat(self._options.export_format)
        if task in export_format.tasks:
            return export_format
        suitable: str = ", ".join(choice.value for choice in ExportFormat if task in choice.tasks)
        raise BatchError(f"{export_format.value} cannot hold {task.value} results; choose one of: {suitable}")

    def _select_preset(self, workspace: Workspace, task: RecognitionTask, family: str, preset_name: str) -> None:
        model_selector: ModelSelector = workspace.models.model_selector
        families: tuple[str, ...] = model_selector.families_of(task)
        if family not in families:
            raise BatchError(f"No {task.value} model family is named {family}; choose one of: {', '.join(families)}")
        preset_names: tuple[str, ...] = model_selector.preset_names_of(task, family)
        if preset_name not in preset_names:
            raise BatchError(f"{family} has no preset {preset_name}; choose one of: {', '.join(preset_names)}")
        self._select_model(workspace, lambda: workspace.models.select_preset(family, preset_name))

    @staticmethod
    def _select_model(workspace: Workspace, select: Callable[[], None]) -> None:
        try:
            select()
        except PermissionError as error:
            raise BatchError(f"{error} Accept the license once in the GUI with the same data directory.") from error
        except (KeyError, ValueError, ModuleNotFoundError) as error:
            raise BatchError(str(error)) from error

    def _apply_classes(self, workspace: Workspace) -> None:
        try:
            edit: Callable[[ClassWorkbench], None] | None = self._class_edit()
            if edit is not None:
                workspace.edit_classes(edit)
            elif workspace.task in self._unread_classes:
                raise ValueError(
                    f"those saved by the GUI for {workspace.task.value} cannot be read: "
                    + self._unread_classes[workspace.task]
                )
        except (OSError, ValueError, KeyError) as error:
            raise BatchError(f"Cannot use the classes: {error}") from error

    def _class_edit(self) -> Callable[[ClassWorkbench], None] | None:
        if self._options.class_names:
            definitions: tuple[ClassDefinition, ...] = tuple(
                ClassDefinition.named(name) for name in self._options.class_names
            )
            return lambda bench: bench.set_classes(definitions)
        if self._options.classes_file is not None:
            return ClassFile(self._options.classes_file).read_edit()
        if self._options.class_set_name is not None:
            name: str = self._options.class_set_name
            saved: ClassSet = ClassSetStore(self._options.data_directory).read_class_set(name)
            return lambda bench: bench.apply_class_set(saved, name, "")
        return None

    def _open(self, workspace: Workspace, scheduler: CallingThreadScheduler) -> None:
        ended: Event = Event()
        results: list[OpenedMedia] = []
        workspace.media_list.open_paths(self._options.paths, is_undoable=False, on_opened=results.append)
        workspace.media_list.when_opened(ended.set)
        scheduler.run_until(ended.is_set)
        if not results:
            raise BatchError(f"The given paths could not be opened. {workspace.notifier.status_message}")
        [opened] = results
        self._unopened = self._unopened_of(opened)
        if not workspace.media:
            raise BatchError(f"No images or videos could be opened in the given paths.{self._listed(self._unopened)}")
        # Decided by the files opened, so where the results go does not depend on what could be recognized.
        self._output_directories = self._output_directories_of(
            tuple(kind for kind in MediaKind if any(item.kind is kind for item in workspace.media))
        )

    @staticmethod
    def _unopened_of(opened: OpenedMedia) -> tuple[str, ...]:
        unopened: list[str] = list(opened.unreadable)
        if opened.missing_count:
            unopened.append(f"{CountedNoun('path').format_count(opened.missing_count)} not found")
        if opened.collection.unreadable_folder_count:
            folders: str = CountedNoun("folder").format_count(opened.collection.unreadable_folder_count)
            unopened.append(f"{folders} that could not be listed")
        if opened.collection.unnameable_count:
            files: str = CountedNoun("file").format_count(opened.collection.unnameable_count)
            unopened.append(f"{files} whose name is not valid UTF-8")
        return tuple(unopened)

    def _require_writable_output(self) -> None:
        for directory in self._output_directories.values():
            try:
                OutputFolderChecker(directory).require_writable()
            except OSError as error:
                raise BatchError(f"Cannot write to the output folder {directory}: {error}") from error

    def _output_directories_of(self, kinds: tuple[MediaKind, ...]) -> dict[MediaKind, Path]:
        output: Path = self._options.output_directory
        return {kind: output if len(kinds) == 1 else output / self._folder_name_of(kind) for kind in kinds}

    def _recognize(self, workspace: Workspace, scheduler: CallingThreadScheduler) -> str | None:
        """Recognize every picture; returns what failed when there are results to export all the same."""
        reply: ActionReply = workspace.jobs.run_all(False)
        match reply.status:
            case ActionStatus.DONE:
                pass
            case ActionStatus.NEEDS_APPROVAL:
                raise BatchError(
                    f"{workspace.models.current_model().preset.label} does not take reference images, so these "
                    + f"classes have no usable query: {', '.join(reply.skipped_class_names)}. Give them prompts, "
                    + "remove them, or choose a model taking reference images."
                )
            case ActionStatus.REJECTED:
                raise BatchError(reply.message)
        scheduler.run_until(lambda: not workspace.is_busy)
        repository: str | None = workspace.jobs.access_repository
        if repository is not None:
            raise BatchError(
                f"The weights of {repository} need a Hugging Face login allowed to download them; log in with "
                + "'hf auth login' and run again."
            )
        failures: list[str] = []
        failed: tuple[str, ...] = tuple(picture.text for picture in workspace.jobs.failed_pictures)
        unreadable: tuple[str, ...] = tuple(key.label for key in workspace.jobs.unreadable_keys)
        if workspace.jobs.run_failure is not None:
            failures.append(f"Infer All failed: {workspace.jobs.run_failure}{self._listed(failed)}")
        elif failed:
            failures.append(
                f"The model failed on {CountedNoun('picture').format_count(len(failed))}:{self._listed(failed)}"
            )
        if unreadable:
            count: str = CountedNoun("picture").format_count(len(unreadable))
            failures.append(f"{count} could not be read:{self._listed(unreadable)}")
        if self._unopened:
            failures.append(f"Not everything could be opened:{self._listed(self._unopened)}")
        if not failures:
            return None
        message: str = "\n".join(failures)
        if not self._is_anything_recognized(workspace):
            raise BatchError(message)
        return message

    @staticmethod
    def _listed(entries: tuple[str, ...]) -> str:
        return "".join(f"\n  {entry}" for entry in entries)

    @staticmethod
    def _is_anything_recognized(workspace: Workspace) -> bool:
        catalog: ResultCatalog | None = workspace.read_model.catalog_of(workspace.models.current_model().profile())
        return catalog is not None and bool(workspace.read_model.recognized_keys(catalog))

    def _export(
        self,
        workspace: Workspace,
        scheduler: CallingThreadScheduler,
        export_format: ExportFormat,
        failures: list[str],
    ) -> tuple[ExportReport, ...]:
        """Export every media kind, adding to ``failures`` what went wrong with one while still exporting the other."""
        profile: ModelProfile = workspace.shown_profile or workspace.models.current_model().profile()
        catalog: ResultCatalog | None = workspace.read_model.catalog_of(profile)
        if catalog is None:
            raise BatchError("Nothing was recognized.")
        recognized: tuple[FrameKey, ...] = workspace.read_model.recognized_keys(catalog)
        kinds: tuple[MediaKind, ...] = tuple(
            kind for kind in MediaKind if any(key.media_kind is kind for key in recognized)
        )
        if not kinds:
            raise BatchError("Nothing was recognized.")
        reports: list[ExportReport] = []
        for kind in kinds:
            directory: Path = self._output_directories[kind]
            request: ExportRequest = ExportRequest(
                options=ExportOptions(
                    export_format=export_format,
                    output_directory=directory,
                    is_confidence_included=self._options.is_confidence_included,
                    is_annotated_image_saved=self._options.is_annotated_image_saved,
                    is_annotated_video_saved=self._options.is_annotated_video_saved,
                ),
                media_kind=kind,
                listed_indices=self._every_finding_of(catalog, recognized) if kind is MediaKind.IMAGE else None,
            )
            try:
                reports.append(self._write(workspace, scheduler, profile, request))
            except BatchError as error:
                failures.append(f"The {self._folder_name_of(kind)} were not exported to {directory}. {error}")
        return tuple(reports)

    @staticmethod
    def _folder_name_of(kind: MediaKind) -> str:
        match kind:
            case MediaKind.IMAGE:
                return "images"
            case MediaKind.VIDEO:
                return "videos"

    @staticmethod
    def _every_finding_of(catalog: ResultCatalog, recognized: tuple[FrameKey, ...]) -> dict[FrameKey, frozenset[int]]:
        listed: dict[FrameKey, frozenset[int]] = {}
        for key in recognized:
            stored: StoredResult | None = catalog.stored_of(key)
            if key.media_kind is MediaKind.IMAGE and stored is not None:
                listed[key] = frozenset(range(stored.result.candidate_count))
        return listed

    @staticmethod
    def _write(
        workspace: Workspace,
        scheduler: CallingThreadScheduler,
        profile: ModelProfile,
        request: ExportRequest,
    ) -> ExportReport:
        failures: list[str | None] = []
        workspace.exports.write(profile, request, failures.append)
        scheduler.run_until(lambda: bool(failures))
        report: ExportReport | None = workspace.exports.last_export
        if failures[0] is not None:
            raise BatchError(f"Export failed: {failures[0]}")
        if report is None:
            raise BatchError(f"Nothing was exported to {request.options.output_directory}.")
        return report

    def _print(self, line: str) -> None:
        print(line, file=self._stream, flush=True)
