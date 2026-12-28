from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import ClassVar

from ...inference import LicenseConsent, ModelSelector, RecognizerSession, WeightsStorage
from ...prompting import PicturePrompts
from ...result_library import ResultLibrary
from ...results import RecognitionTask
from ...storage import ClassSet, RestoredMedia, ResultsSnapshot
from ...vocabulary import ClassDefinition
from ..classes.picture_prompt_editor import PicturePromptEditor
from ..classes.prompt_assembler import PromptAssembler
from ..classes.workbench import ClassWorkbench
from ..exporting.coordinator import ExportCoordinator
from ..jobs.access_wait import WeightsAccessWait
from ..jobs.background_planner import BackgroundPlanner
from ..jobs.coordinator import InferenceCoordinator
from ..jobs.engine import InferenceEngine
from ..jobs.outcome_handler import InferenceOutcomeHandler
from ..messages.status_message import StatusMessage
from ..messages.status_notifier import StatusNotifier
from ..open_media.file_watcher import OpenFileWatcher
from ..open_media.media_list import MediaList
from ..playback.preparer import PlaybackPreparer
from ..recognition.model_choice import ModelChoice
from ..recognition.settings import RecognitionSettings
from ..recognition.text_templates import TextTemplateLibrary
from ..result_read_model import ResultReadModel
from ..review.profiles import ResultProfiles
from ..review.settings import ReviewSettings
from ..saved_results import SavedResults
from ..scheduling.deferred_saver import DeferredSaver
from ..scheduling.task_scheduler import TaskScheduler
from ..session_mapper import SessionMapper
from ..stores import WorkspaceStores
from ..working_state import WorkingState
from .parts import WorkspaceParts


class WorkspaceBuilder:
    """
    Creates the parts of a workspace over one data directory, restores what they remember and connects them.

    The parts creating recognition jobs and the parts interrupting or resuming them need one another, so the latter
    reach the jobs through callbacks, which must not be called before ``build`` returns.
    """

    DEFAULT_CLASS_NAMES: ClassVar[tuple[str, ...]] = ("person", "car", "dog")
    DEFAULT_TASK: ClassVar[RecognitionTask] = RecognitionTask.DETECTION
    SAVE_DELAY_SECONDS: ClassVar[float] = 2.0

    def __init__(
        self,
        model_selector: ModelSelector,
        stores: WorkspaceStores,
        scheduler: TaskScheduler,
        session: RecognizerSession | None,
        weights_storage: WeightsStorage | None,
        show: Callable[[Path, int | None], None],
        model_chosen: Callable[[], None],
        settings_changed: Callable[[], None],
    ) -> None:
        """
        Create the settings every part shares; ``build`` creates the parts.

        Parameters
        ----------
        model_selector : ModelSelector
            Presets of every task and the devices of this machine.
        stores : WorkspaceStores
            Data directory read at start and written after changes.
        scheduler : TaskScheduler
            Thread owning the workspace.
        session : RecognizerSession | None
            Session keeping the loaded model; ``None`` for a new one.
        weights_storage : WeightsStorage | None
            Downloaded weights of the presets; ``None`` for the caches of this computer.
        show : Callable[[Path, int | None], None]
            Shows an open file at a frame.
        model_chosen : Callable[[], None]
            Told after another model or other options were chosen.
        settings_changed : Callable[[], None]
            Saves the session, tells the views the state and results changed and restarts the background.
        """
        self._model_selector: ModelSelector = model_selector
        self._stores: WorkspaceStores = stores
        self._scheduler: TaskScheduler = scheduler
        self._recognizer_session: RecognizerSession | None = session
        self._weights_storage: WeightsStorage | None = weights_storage
        self._show: Callable[[Path, int | None], None] = show
        self._model_chosen: Callable[[], None] = model_chosen
        self._settings_changed: Callable[[], None] = settings_changed
        self._notifier: StatusNotifier = StatusNotifier()
        self._working: WorkingState = WorkingState()
        self._settings: RecognitionSettings = RecognitionSettings(
            task=self.DEFAULT_TASK if self.DEFAULT_TASK in model_selector.tasks else model_selector.tasks[0]
        )
        self._planner: BackgroundPlanner = BackgroundPlanner()

    def build(self) -> WorkspaceParts:
        """
        Create and connect the parts.

        Returns
        -------
        WorkspaceParts
            Parts holding the remembered results, classes and review criteria; the session is not applied yet.

        Raises
        ------
        RuntimeError
            If the saved results or remembered classes can neither be read nor be set aside.
        """
        stores: WorkspaceStores = self._stores
        library: ResultLibrary = self._load_results()
        results_saver: DeferredSaver[ResultsSnapshot] = self._deferred_saver(
            lambda: stores.results_store.snapshot(library),
            lambda snapshot: self._write_results(snapshot, saved_results),
            "Could not save the results",
        )
        saved_results: SavedResults = SavedResults(stores.results_store, library, results_saver, self._notifier)
        review: ReviewSettings = ReviewSettings(
            stores.class_threshold_store,
            stores.duplicate_suppression_store,
            stores.label_mode_store,
            self._settings,
            self._notifier,
        )

        def class_renamed(previous: ClassDefinition, renamed: ClassDefinition) -> None:
            review.rename_class(previous, renamed)
            library.rename_class(self._settings.task, previous.name, renamed.name)

        workbench: ClassWorkbench = self._restored_workbench(class_renamed)
        models: ModelChoice = ModelChoice(
            self._model_selector,
            LicenseConsent(stores.license_consent_store.load()),
            stores.license_consent_store,
            WeightsStorage.on_this_computer() if self._weights_storage is None else self._weights_storage,
            self._settings,
            self._planner,
            self._notifier,
            lambda: jobs.is_busy,
            self._model_chosen,
        )
        read_model: ResultReadModel = ResultReadModel(
            self._working, self._settings, library, workbench, review, self._planner
        )
        session: SessionMapper = SessionMapper(
            self._model_selector,
            models.license_consent,
            stores.session_store,
            self._notifier,
            self._working,
            self._settings,
        )
        exports: ExportCoordinator = ExportCoordinator(
            self._scheduler,
            self._notifier,
            self._working,
            library,
            read_model,
            review,
            workbench,
            lambda: models.current_model().profile(),
            lambda: jobs.is_busy,
            lambda: jobs.resume_background(),
        )
        profiles: ResultProfiles = ResultProfiles(
            self._working,
            self._settings,
            library,
            read_model,
            self._planner,
            self._notifier,
            results_saver,
            saved_results,
            models.current_model,
            lambda: jobs.interrupt_background(),
            lambda: jobs.resume_background(),
            lambda removed: jobs.stop_jobs_of(removed),
        )
        access_wait: WeightsAccessWait = WeightsAccessWait()
        outcome_handler: InferenceOutcomeHandler = InferenceOutcomeHandler(
            self._working,
            library,
            read_model,
            self._planner,
            access_wait,
            self._notifier,
            results_saver,
            lambda: jobs.is_worker_idle,
            lambda: jobs.continue_background(),
        )
        jobs: InferenceCoordinator = InferenceCoordinator(
            InferenceEngine(self._scheduler, outcome_handler, self._recognizer_session),
            self._planner,
            access_wait,
            self._working,
            self._settings,
            read_model,
            PromptAssembler(self._working, workbench),
            workbench,
            self._notifier,
            exports,
            profiles,
            session,
            models.current_model,
            stores.model_unloading_store,
        )
        playback: PlaybackPreparer = PlaybackPreparer(
            self._scheduler, stores.playback_store, self._working, self._notifier, session.media_paths
        )

        def media_added() -> None:
            # A copy being trimmed meanwhile must know that its video is open again.
            playback.follow_open_files()
            jobs.resume_background()

        return WorkspaceParts(
            notifier=self._notifier,
            working=self._working,
            settings=self._settings,
            library=library,
            results_saver=results_saver,
            saved_results=saved_results,
            class_savers={task: self._class_saver(workbench, task) for task in RecognitionTask},
            review=review,
            text_templates=TextTemplateLibrary(stores.text_template_store, self._model_selector, self._notifier),
            workbench=workbench,
            planner=self._planner,
            models=models,
            read_model=read_model,
            playback=playback,
            session=session,
            exports=exports,
            profiles=profiles,
            jobs=jobs,
            media_list=MediaList(
                self._scheduler,
                self._working,
                self._settings,
                session,
                self._notifier,
                saved_results,
                self._show,
                media_added,
                self._settings_changed,
                workbench.forget_drawing_steps_except,
            ),
            file_watcher=OpenFileWatcher(
                self._scheduler, self._working, self._notifier, lambda changed: self._files_changed(changed, jobs)
            ),
            picture_prompts=PicturePromptEditor(
                self._working,
                self._settings,
                workbench,
                stores.picture_prompt_store,
                self._planner,
                self._notifier,
                models.current_model,
                jobs.restart_background,
            ),
        )

    def _files_changed(self, changed: frozenset[Path], jobs: InferenceCoordinator) -> None:
        # A replaced file may be readable now.
        self._planner.forget_failures_on(changed)
        jobs.continue_background()

    def _load_results(self) -> ResultLibrary:
        try:
            library: ResultLibrary = self._stores.results_store.load_profiles()
        except (OSError, ValueError) as error:
            try:
                kept_path: Path = self._stores.results_store.set_aside()
            except OSError as rename_error:
                raise RuntimeError(
                    f"The saved results {self._stores.results_store.path} cannot be read ({error}) "
                    + f"nor set aside ({rename_error}); move the file away and start again."
                ) from error
            self._warn_at_start(f"Could not restore the saved results: {error}. They were kept as {kept_path.name}.")
            return ResultLibrary()
        return library

    def _write_results(self, snapshot: ResultsSnapshot, saved_results: SavedResults) -> None:
        try:
            self._stores.results_store.write(snapshot)
        finally:
            late: tuple[RestoredMedia, ...] = self._stores.results_store.take_late_media()
            if late:
                self._scheduler.dispatch(lambda: saved_results.add_late(late))

    def _restored_workbench(self, class_renamed: Callable[[ClassDefinition, ClassDefinition], None]) -> ClassWorkbench:
        workbench: ClassWorkbench = ClassWorkbench(self._stores.class_set_store, self._settings, class_renamed)
        remembered_prompts: dict[RecognitionTask, PicturePrompts] = self._stores.picture_prompt_store.load()
        default_classes: ClassSet = ClassSet(tuple(ClassDefinition.named(name) for name in self.DEFAULT_CLASS_NAMES))
        for task in RecognitionTask:
            remembered_classes: ClassSet | None = self._remembered_classes(task, remembered_prompts[task])
            workbench.restore(
                task, default_classes if remembered_classes is None else remembered_classes, remembered_prompts[task]
            )
        return workbench

    def _remembered_classes(self, task: RecognitionTask, prompts: PicturePrompts) -> ClassSet | None:
        try:
            return self._stores.class_list_store.load(task)
        except (OSError, ValueError) as error:
            try:
                # The drawings of classes that are not listed any more are dropped, also from their file.
                drawings_path: Path | None = (
                    self._stores.picture_prompt_store.keep_copy() if prompts.exemplars or prompts.marks else None
                )
                kept_path: Path = self._stores.class_list_store.set_aside(task)
            except OSError as rename_error:
                raise RuntimeError(
                    f"The remembered classes of {task.value} cannot be read ({error}) nor kept aside ({rename_error}); "
                    + "close the program using them and start again."
                ) from error
            self._warn_at_start(
                f"Could not restore the classes of {task.value}, so it starts with the default ones: {error}. "
                + f"The file was kept as {kept_path.name}"
                + ("." if drawings_path is None else f", and the drawings on the pictures as {drawings_path.name}.")
            )
            return None

    def _warn_at_start(self, message: str) -> None:
        # Only the latest warning is shown, so those of the start are told together.
        earlier: StatusMessage | None = self._notifier.warning
        self._notifier.inform(message if earlier is None else f"{earlier.text}\n{message}", is_warning=True)

    def _class_saver(self, workbench: ClassWorkbench, task: RecognitionTask) -> DeferredSaver[ClassSet]:
        return self._deferred_saver(
            partial(workbench.class_set_of, task),
            partial(self._stores.class_list_store.save, task),
            "Could not remember the classes",
        )

    def _deferred_saver[SnapshotT](
        self, snapshot: Callable[[], SnapshotT], write: Callable[[SnapshotT], None], failure_text: str
    ) -> DeferredSaver[SnapshotT]:
        return DeferredSaver(
            self._scheduler,
            self.SAVE_DELAY_SECONDS,
            snapshot,
            write,
            lambda error: self._notifier.alert(failure_text, str(error)),
        )
