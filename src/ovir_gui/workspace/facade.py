import logging
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from open_vocabulary_classification import PromptAggregation
from PIL import Image

from ..inference import (
    ClassificationOverrides,
    ModelProfile,
    ModelSelector,
    ModelSetup,
    RecognizerSession,
    WeightsStorage,
)
from ..media import FrameKey, InferenceMode, MediaItem, VideoSampling
from ..prompting import ReferenceImage
from ..result_library import ResultLibrary
from ..results import RecognitionTask
from ..storage import ClassSet, ResultsSnapshot
from .assembly.builder import WorkspaceBuilder
from .assembly.parts import WorkspaceParts
from .classes.picture_prompt_editor import PicturePromptEditor
from .classes.saved_sets import SavedClassSets
from .classes.workbench import ClassWorkbench
from .exporting.coordinator import ExportCoordinator
from .jobs.background_planner import BackgroundPlanner
from .jobs.coordinator import InferenceCoordinator
from .jobs.progress import RunProgress
from .messages.status_notifier import StatusNotifier
from .messages.topic import WorkspaceTopic
from .open_media.closed_uploads import ClosedUploads
from .open_media.file_watcher import OpenFileWatcher
from .open_media.media_list import MediaList
from .open_media.missing_file_results import MissingFileResults
from .playback.preparer import PlaybackPreparer
from .recognition.model_choice import ModelChoice
from .recognition.settings import RecognitionSettings
from .recognition.text_templates import TextTemplateLibrary
from .result_read_model import ResultReadModel
from .review.profiles import ResultProfiles
from .review.settings import ReviewSettings
from .scheduling.deferred_saver import DeferredSaver
from .scheduling.task_scheduler import TaskScheduler
from .session_mapper import SessionMapper
from .stores import WorkspaceStores
from .working_state import WorkingState

LOGGER: logging.Logger = logging.getLogger(__name__)


class Workspace:
    """
    Everything the user works on, independent of any user interface.

    It covers the open images and videos, the shown picture, the classes, the model of every task, the stored results
    and the recognition jobs of the worker thread.

    The workspace lives on one owning thread, like the GUI thread of a desktop application: every method is called
    there, and the worker hands its outcomes back through the ``TaskScheduler``. Views follow it through its
    ``notifier``, told which parts changed and which notices to show. The workspace coordinates its parts: the
    ``read_model`` answering what the results say, the ``review`` settings, the ``playback`` copies of videos, the
    ``closed_uploads``, the ``missing_file_results``, the ``saved_class_sets`` and the ``exports``. Views and the batch
    run go through these parts and the workspace's own methods, never through its stores or its stored results.

    An image is recognized once; a video on its sampled frames (every ``VideoSampling.frame_step``-th frame), and any
    other frame on request. Results are kept per model profile, so switching tasks or models keeps every result.
    With auto inference on, pictures without an up-to-date result of the selected model are recognized in the
    background as far as the inference mode allows: the shown picture only, or every picture with the shown media
    first. While the shown video plays, its frames ahead of playback are recognized first, so the player can show them
    as it goes. A foreground job (Infer, Infer All, Update Outdated) interrupts it after the current
    mini-batch. Every task keeps its own classes and drawings, shown again when the task is chosen. Editing the classes
    keeps every result and reports pictures recognized with other classes as outdated, as it does with pictures whose
    file was replaced, once ``watch_files`` was called.
    Results are saved shortly after every change, the session whenever it changes.
    """

    def __init__(
        self,
        model_selector: ModelSelector,
        stores: WorkspaceStores,
        scheduler: TaskScheduler,
        session: RecognizerSession | None = None,
        weights_storage: WeightsStorage | None = None,
    ) -> None:
        """
        Build the parts and take over what the last run remembered.

        Parameters
        ----------
        model_selector : ModelSelector
            Presets of every task and the devices of this machine.
        stores : WorkspaceStores
            Data directory read at start and written after changes.
        scheduler : TaskScheduler
            Thread owning the workspace.
        session : RecognizerSession | None, optional
            Session keeping the loaded model; a new one by default.
        weights_storage : WeightsStorage | None, optional
            Downloaded weights of the presets; the caches of this computer by default.
        """
        self._stores: WorkspaceStores = stores
        parts: WorkspaceParts = WorkspaceBuilder(
            model_selector,
            stores,
            scheduler,
            session,
            weights_storage,
            self.show,
            self._model_chosen,
            lambda: self._settings_changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS),
        ).build()
        self._notifier: StatusNotifier = parts.notifier
        self._working: WorkingState = parts.working
        self._settings: RecognitionSettings = parts.settings
        self._library: ResultLibrary = parts.library
        self._results_saver: DeferredSaver[ResultsSnapshot] = parts.results_saver
        self._class_savers: dict[RecognitionTask, DeferredSaver[ClassSet]] = parts.class_savers
        self._review: ReviewSettings = parts.review
        self._text_templates: TextTemplateLibrary = parts.text_templates
        self._workbench: ClassWorkbench = parts.workbench
        self._planner: BackgroundPlanner = parts.planner
        self._models: ModelChoice = parts.models
        self._read_model: ResultReadModel = parts.read_model
        self._playback: PlaybackPreparer = parts.playback
        self._session: SessionMapper = parts.session
        self._exports: ExportCoordinator = parts.exports
        self._profiles: ResultProfiles = parts.profiles
        self._jobs: InferenceCoordinator = parts.jobs
        self._media_list: MediaList = parts.media_list
        self._file_watcher: OpenFileWatcher = parts.file_watcher
        self._picture_prompts: PicturePromptEditor = parts.picture_prompts
        self._closed_uploads: ClosedUploads = ClosedUploads(
            stores.upload_store,
            stores.playback_store,
            parts.saved_results,
            self._notifier,
            self._session.media_paths,
            lambda: self._media_list.restorable_paths,
            lambda paths: self._media_list.forget_steps_on(paths),
        )
        self._missing_file_results: MissingFileResults = MissingFileResults(
            stores.results_store, parts.saved_results, self._notifier, self._session.media_paths
        )
        self._saved_class_sets: SavedClassSets = SavedClassSets(stores.class_set_store, self._workbench, self._notifier)
        self._session.apply_stored()
        self._library.apply_aggregation(self._aggregation())
        self._profiles.show_profile_of_task()
        self._playback.clean_up()
        scheduler.run_blocking(
            stores.upload_store.remove_abandoned_partials,
            lambda _: None,
            lambda error: LOGGER.warning("Could not delete the partial files of cut-off uploads.", exc_info=error),
        )

    @property
    def models(self) -> ModelChoice:
        """
        Model chosen for each task and the accepted licenses.

        Returns
        -------
        ModelChoice
            Model choice of the workspace.
        """
        return self._models

    @property
    def notifier(self) -> StatusNotifier:
        """
        Observers of the workspace with the status and activity messages they show.

        Returns
        -------
        StatusNotifier
            Notifier of the workspace.
        """
        return self._notifier

    @property
    def read_model(self) -> ResultReadModel:
        """
        What the stored results say about the open media.

        Returns
        -------
        ResultReadModel
            Statuses, summaries, statistics and comparison of the results.
        """
        return self._read_model

    @property
    def review(self) -> ReviewSettings:
        """
        Label mode, minimums and duplicate suppression of the review, per task.

        Returns
        -------
        ReviewSettings
            Review settings; changing them only filters the stored results again.
        """
        return self._review

    @property
    def text_templates(self) -> TextTemplateLibrary:
        """
        Text templates saved for reuse by every classifier.

        Returns
        -------
        TextTemplateLibrary
            Saved templates of the data directory.
        """
        return self._text_templates

    @property
    def playback(self) -> PlaybackPreparer:
        """
        Browser-playable copies of the open videos.

        Returns
        -------
        PlaybackPreparer
            State and preparation of the copies.
        """
        return self._playback

    @property
    def exports(self) -> ExportCoordinator:
        """
        Exports of the stored results.

        Returns
        -------
        ExportCoordinator
            Running and last finished export.
        """
        return self._exports

    @property
    def jobs(self) -> InferenceCoordinator:
        """
        Recognition jobs, foreground and background.

        Returns
        -------
        InferenceCoordinator
            Coordinator starting, cancelling and reporting the jobs.
        """
        return self._jobs

    @property
    def profiles(self) -> ResultProfiles:
        """
        Shown and compared result profiles and the review of their findings.

        Returns
        -------
        ResultProfiles
            Profiles of the stored results.
        """
        return self._profiles

    @property
    def media_list(self) -> MediaList:
        """
        Opening and closing the images and videos of the current task.

        Returns
        -------
        MediaList
            Media list of the workspace.
        """
        return self._media_list

    @property
    def closed_uploads(self) -> ClosedUploads:
        """
        Uploaded files no task has open, which can be deleted with their results.

        Returns
        -------
        ClosedUploads
            Closed uploads of the workspace.
        """
        return self._closed_uploads

    @property
    def missing_file_results(self) -> MissingFileResults:
        """
        Saved results of media files that no longer exist and their deletion.

        Returns
        -------
        MissingFileResults
            Results of missing files of the data directory.
        """
        return self._missing_file_results

    @property
    def picture_prompts(self) -> PicturePromptEditor:
        """
        Exemplar boxes and object marks drawn on the pictures of the current task, with undo and redo.

        Returns
        -------
        PicturePromptEditor
            Editor of the drawings.
        """
        return self._picture_prompts

    @property
    def saved_class_sets(self) -> SavedClassSets:
        """
        Class sets saved in the data directory, to save the classes as, load them from, rename, delete and import.

        Returns
        -------
        SavedClassSets
            Saved class sets of the workspace.
        """
        return self._saved_class_sets

    @property
    def upload_directory(self) -> Path:
        """
        Folder receiving the files uploaded from a browser.

        Returns
        -------
        Path
            Upload folder of the data directory.
        """
        return self._stores.upload_store.directory

    def save_upload(self, relative_name: str, content: BinaryIO) -> Path:
        """
        Store one uploaded file in the upload folder; it runs off the owning thread and opens nothing.

        Parameters
        ----------
        relative_name : str
            File name sent by the browser, possibly with the folders it was dropped in.
        content : BinaryIO
            File content, read from its current position to its end.

        Returns
        -------
        Path
            Stored file: an existing copy with the same content, or a new file.

        Raises
        ------
        OSError
            If the file cannot be written.
        """
        return self._stores.upload_store.save(relative_name, content)

    @property
    def media(self) -> tuple[MediaItem, ...]:
        """
        Open images and videos.

        Returns
        -------
        tuple[MediaItem, ...]
            Media in list order.
        """
        return tuple(self._working.media.values())

    def media_item(self, path: Path) -> MediaItem:
        """
        One open file.

        Parameters
        ----------
        path : Path
            Open image or video.

        Returns
        -------
        MediaItem
            The item.

        Raises
        ------
        KeyError
            If the file is not open.
        """
        return self._working.media_item(path)

    @property
    def current_key(self) -> FrameKey | None:
        """
        Shown image or video frame.

        Returns
        -------
        FrameKey | None
            ``None`` while nothing is open.
        """
        return self._working.current_key

    @property
    def current_item(self) -> MediaItem | None:
        """
        Shown file.

        Returns
        -------
        MediaItem | None
            ``None`` while nothing is open.
        """
        return self._working.current_item

    @property
    def sampling(self) -> VideoSampling:
        """
        Sampled frames of videos in the current task.

        Returns
        -------
        VideoSampling
            Sampling of the current task.
        """
        return self._settings.sampling

    @property
    def inference_mode(self) -> InferenceMode:
        """
        Which pictures of the current task are inferred, automatically while the user works and by Infer.

        Returns
        -------
        InferenceMode
            Mode of the current task.
        """
        return self._settings.inference_mode

    @property
    def is_auto_inference(self) -> bool:
        """
        Whether the pictures of the inference mode are inferred automatically while the user works.

        Returns
        -------
        bool
            False when pictures are inferred only at the user's request.
        """
        return self._settings.is_auto_inference

    @property
    def task(self) -> RecognitionTask:
        """
        Task chosen in the model settings.

        Returns
        -------
        RecognitionTask
            Current task.
        """
        return self._settings.task

    @property
    def workbench(self) -> ClassWorkbench:
        """
        Classes of the current task with their phrases and reference images.

        Returns
        -------
        ClassWorkbench
            Classes; edit them through ``edit_classes``.
        """
        return self._workbench

    @property
    def class_names(self) -> tuple[str, ...]:
        """
        Names of the classes of the current task.

        Returns
        -------
        tuple[str, ...]
            Names in class-id order.
        """
        return self._workbench.class_names

    def reference_pixels(self, reference_image: ReferenceImage) -> Image.Image:
        """
        Pixels of a reference image of the current classes.

        Parameters
        ----------
        reference_image : ReferenceImage
            Reference image by name and digest.

        Returns
        -------
        Image.Image
            Its pixels.

        Raises
        ------
        KeyError
            If no class of the current task holds the reference image.
        """
        return self._workbench.reference_board.pixels_of(reference_image)

    @property
    def shown_profile(self) -> ModelProfile | None:
        """
        Profile whose results are shown.

        Returns
        -------
        ModelProfile | None
            ``None`` while no results of the current task are shown.
        """
        return self._working.shown_profile

    @property
    def compared_profile(self) -> ModelProfile | None:
        """
        Profile compared with the shown one.

        Returns
        -------
        ModelProfile | None
            ``None`` while none is compared.
        """
        return self._working.compared_profile

    @property
    def progress(self) -> RunProgress | None:
        """
        Progress of the foreground job.

        Returns
        -------
        RunProgress | None
            ``None`` while none runs.
        """
        return self._working.progress

    @property
    def is_busy(self) -> bool:
        """
        Whether a foreground job or an export is in progress.

        Returns
        -------
        bool
            True while the user waits for a job.
        """
        return self._jobs.is_busy

    def show(self, path: Path, frame_index: int | None = None, is_playing: bool = False) -> None:
        """
        Show an open image, or a frame of an open video; it is recognized first when it has no up-to-date result.

        Parameters
        ----------
        path : Path
            Open file.
        frame_index : int | None, optional
            Frame of a video, clamped to its frames; the first frame when ``None`` and the video was not shown.
        is_playing : bool, optional
            Whether the video plays from the frame, so automatic inference recognizes the frames ahead of it first.

        Raises
        ------
        KeyError
            If the file is not open.
        """
        item: MediaItem = self.media_item(path)
        current: FrameKey | None = self._working.current_key
        if frame_index is None and current is not None and current.path == path:
            frame_index = current.frame_index
        key: FrameKey = item.key_at(frame_index)
        is_playing = is_playing and item.is_video
        is_playing_changed: bool = is_playing != self._working.is_playing
        if key == current and not is_playing_changed:
            return
        self._working.is_playing = is_playing
        if key != current:
            self._working.current_key = key
            self._session.save()
        self._notifier.changed(WorkspaceTopic.STATE)
        if is_playing_changed:
            self._jobs.restart_background()
        else:
            self._jobs.prioritize_shown()

    def set_sampling(self, frame_step: int) -> None:
        """
        Recognize every ``frame_step``-th frame of videos in the current task; results of other frames are kept.

        Parameters
        ----------
        frame_step : int
            Distance between sampled frames.

        Raises
        ------
        ValueError
            If the step is not positive.
        """
        sampling: VideoSampling = VideoSampling(frame_step)
        if sampling == self._settings.sampling:
            return
        self._settings.sampling = sampling
        self._settings_changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)

    def set_inference(self, mode: InferenceMode, is_auto: bool) -> None:
        """
        Choose which pictures of the current task are inferred, and whether automatically.

        Parameters
        ----------
        mode : InferenceMode
            New mode.
        is_auto : bool
            Whether the pictures of the mode are inferred automatically while the user works.
        """
        if mode is self._settings.inference_mode and is_auto == self._settings.is_auto_inference:
            return
        self._settings.inference_mode = mode
        self._settings.is_auto_inference = is_auto
        self._settings_changed(WorkspaceTopic.STATE)

    def select_task(self, task: RecognitionTask) -> None:
        """
        Switch to another task.

        Its model, classes, media, results, compared results, class minimums, sampling and inference choices are shown.

        Parameters
        ----------
        task : RecognitionTask
            Task with at least one preset.

        Raises
        ------
        ValueError
            If a foreground job runs or the task has no preset.
        """
        if self.is_busy:
            raise ValueError("The task cannot be changed while an inference is running.")
        if task not in self._models.model_selector.tasks:
            raise ValueError(f"No {task.value} models are available.")
        if task is self._settings.task:
            return
        self._working.switch_media(self._settings.task, task)
        kept_comparison: ModelProfile | None = self._working.switch_comparison(self._settings.task, task)
        self._settings.task = task
        self._planner.unpin()
        self._profiles.show_profile_of_task()
        self._profiles.restore_comparison(kept_comparison)
        self._settings_changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)
        self._media_list.restore_session()

    def edit_classes(self, edit: Callable[[ClassWorkbench], object]) -> None:
        """
        Change the classes, phrases or reference images of the current task.

        They are remembered with their reference images and the drawings that follow them, and outdated pictures are
        recognized again.

        Parameters
        ----------
        edit : Callable[[ClassWorkbench], object]
            Edit applied to the workbench; an error it raises is passed on and nothing else happens.
        """
        edit(self._workbench)
        self._class_savers[self._settings.task].save_soon()
        self._picture_prompts.save()
        self._planner.forget_failures()
        self._notifier.changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS, WorkspaceTopic.CLASS_SETS)
        self._jobs.restart_background()

    def undo_classes(self) -> None:
        """
        Take back the last edit of the classes of the current task.

        Raises
        ------
        IndexError
            If there is nothing to undo.
        """
        description: str | None = self._workbench.undo_description
        self.edit_classes(ClassWorkbench.undo)
        self._notifier.inform(f"Undid {description}.")

    def redo_classes(self) -> None:
        """
        Apply the last undone edit of the classes of the current task again.

        Raises
        ------
        IndexError
            If there is nothing to redo.
        """
        description: str | None = self._workbench.redo_description
        self.edit_classes(ClassWorkbench.redo)
        self._notifier.inform(f"Redid {description}.")

    def watch_files(self) -> None:
        """Notice from now on when an open file is replaced on disk, so its results are outdated."""
        self._file_watcher.start()

    def stop(self) -> None:
        """
        Stop watching the files and preparing playable copies, and ask a running export and the worker to quit.

        Returns without waiting; the export removes the files it created.
        """
        self._file_watcher.stop()
        self._playback.stop()
        self._exports.cancel()
        self._jobs.stop()

    def wait_until_stopped(self, timeout_seconds: float) -> bool:
        """
        Wait until the recognition worker has quit after ``stop``; the only method safe to call from another thread.

        Parameters
        ----------
        timeout_seconds : float
            Longest wait; a worker still busy afterwards is left behind.

        Returns
        -------
        bool
            Whether the worker has quit.
        """
        return self._jobs.join(timeout_seconds)

    def save_now(self) -> None:
        """Write unsaved results and classes and the session on the calling thread, e.g. when the application quits."""
        self._notifier.save_reporting_failure(self._results_saver.save_now, "Could not save the results")
        for class_saver in self._class_savers.values():
            self._notifier.save_reporting_failure(class_saver.save_now, "Could not remember the classes")
        self._session.save()

    def _aggregation(self) -> PromptAggregation:
        setup: ModelSetup | None = self._settings.setups.get(RecognitionTask.CLASSIFICATION)
        if (
            setup is None
            or not isinstance(setup.overrides, ClassificationOverrides)
            or setup.overrides.aggregation is None
        ):
            return self._library.aggregation
        return setup.overrides.aggregation

    def _model_chosen(self) -> None:
        aggregation: PromptAggregation = self._aggregation()
        if aggregation == self._library.aggregation:
            self._settings_changed(WorkspaceTopic.STATE)
            return
        self._library.apply_aggregation(aggregation)
        self._results_saver.schedule()
        self._settings_changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)

    def _settings_changed(self, *topics: WorkspaceTopic) -> None:
        self._session.save()
        self._playback.follow_open_files()
        self._notifier.changed(*topics)
        self._jobs.restart_background()
