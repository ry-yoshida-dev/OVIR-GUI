from collections.abc import Callable, Collection, Iterable, Iterator
from typing import ClassVar

from ...inference import ModelProfile, RecognitionModel
from ...media import FrameKey, MediaItem
from ...prompting import LabeledPrompt, PromptMode
from ...result_library import ResultCatalog
from ...storage import ModelUnloadingStore
from ..classes.prompt_assembler import PromptAssembler
from ..classes.prompt_preparation import PromptPreparation
from ..classes.workbench import ClassWorkbench
from ..exporting.coordinator import ExportCoordinator
from ..messages.action_reply import ActionReply
from ..messages.action_status import ActionStatus
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from ..recognition.settings import RecognitionSettings
from ..result_read_model import ResultReadModel
from ..review.profiles import ResultProfiles
from ..session_mapper import SessionMapper
from ..working_state import WorkingState
from .access_wait import WeightsAccessWait
from .background_planner import BackgroundPlanner
from .engine import InferenceEngine
from .failed_picture import FailedPicture
from .inference import InferenceJob
from .progress import RunProgress
from .purpose import JobPurpose


class InferenceCoordinator:
    """
    Starts recognition jobs on the ``InferenceEngine``.

    Foreground jobs recognize what the user asks for; background jobs recognize what the inference mode covers whenever
    the engine is idle.

    A foreground job runs one at a time and refuses to start while another one or an export runs. Background jobs
    follow the ``BackgroundPlanner``: a picture redrawn by the user first, then the pictures of the mode with the shown
    media first, frames ahead of a playing video before the others. A model needing weights the Hugging Face account
    may not download yet pauses the background until the user logs in, switches models or retries, and the job the
    user asked for runs again once they log in.

    The loaded model is unloaded after the remembered minutes without inference, if the user chose any.
    """

    IDLE_MINUTE_CHOICES: ClassVar[tuple[int, ...]] = (5, 15, 60)

    def __init__(
        self,
        engine: InferenceEngine,
        planner: BackgroundPlanner,
        access_wait: WeightsAccessWait,
        working: WorkingState,
        settings: RecognitionSettings,
        read_model: ResultReadModel,
        prompts: PromptAssembler,
        workbench: ClassWorkbench,
        notifier: StatusNotifier,
        exports: ExportCoordinator,
        profiles: ResultProfiles,
        session: SessionMapper,
        current_model: Callable[[], RecognitionModel],
        unloading_store: ModelUnloadingStore,
    ) -> None:
        """
        Connect the coordinator to the worker and to what the jobs are built from.

        Parameters
        ----------
        engine : InferenceEngine
            Worker running the jobs.
        planner : BackgroundPlanner
            What the background recognizes next.
        access_wait : WeightsAccessWait
            Recognition waiting for the user to log in to Hugging Face.
        working : WorkingState
            Open media, shown picture and progress.
        settings : RecognitionSettings
            Inference mode and whether it runs automatically.
        read_model : ResultReadModel
            Pictures needing recognition.
        prompts : PromptAssembler
            Prompts of the jobs.
        workbench : ClassWorkbench
            Classes and drawings the jobs need.
        notifier : StatusNotifier
            Views told about refused requests.
        exports : ExportCoordinator
            Export keeping the workspace busy while it writes.
        profiles : ResultProfiles
            Shown profile, switched to the profile of a starting job.
        session : SessionMapper
            Session saved when automatic inference is turned off.
        current_model : Callable[[], RecognitionModel]
            Model chosen for the current task.
        unloading_store : ModelUnloadingStore
            Minutes without inference before the model is unloaded; a stored value not among ``IDLE_MINUTE_CHOICES``
            keeps the model loaded.
        """
        self._engine: InferenceEngine = engine
        self._planner: BackgroundPlanner = planner
        self._access_wait: WeightsAccessWait = access_wait
        self._working: WorkingState = working
        self._settings: RecognitionSettings = settings
        self._read_model: ResultReadModel = read_model
        self._prompts: PromptAssembler = prompts
        self._workbench: ClassWorkbench = workbench
        self._notifier: StatusNotifier = notifier
        self._exports: ExportCoordinator = exports
        self._profiles: ResultProfiles = profiles
        self._session: SessionMapper = session
        self._current_model: Callable[[], RecognitionModel] = current_model
        self._unloading_store: ModelUnloadingStore = unloading_store
        stored_minutes: int | None = unloading_store.load()
        self._idle_unload_minutes: int | None = stored_minutes if stored_minutes in self.IDLE_MINUTE_CHOICES else None
        self._apply_idle_unload()

    @property
    def is_busy(self) -> bool:
        """
        Whether a foreground job or an export is in progress.

        Returns
        -------
        bool
            True while the user waits for a job.
        """
        return self._engine.is_busy or self._exports.is_exporting

    @property
    def idle_unload_minutes(self) -> int | None:
        """
        Minutes without inference after which the loaded model is unloaded.

        Returns
        -------
        int | None
            One of ``IDLE_MINUTE_CHOICES``; ``None`` while the model stays loaded.
        """
        return self._idle_unload_minutes

    def set_idle_unload_minutes(self, minutes: int | None) -> None:
        """
        Change and remember after how many minutes without inference the loaded model is unloaded.

        Parameters
        ----------
        minutes : int | None
            One of ``IDLE_MINUTE_CHOICES``; ``None`` keeps the model loaded.

        Raises
        ------
        ValueError
            If ``minutes`` is not one of the choices.
        """
        if minutes is not None and minutes not in self.IDLE_MINUTE_CHOICES:
            raise ValueError(f"The model can be unloaded after {self.IDLE_MINUTE_CHOICES} minutes, not {minutes}.")
        self._idle_unload_minutes = minutes
        self._apply_idle_unload()
        self._notifier.save_reporting_failure(
            lambda: self._unloading_store.save(minutes), "Could not save when to unload the model"
        )
        self._notifier.changed(WorkspaceTopic.STATE)

    @property
    def is_worker_idle(self) -> bool:
        """
        Whether the worker has nothing to do.

        Returns
        -------
        bool
            True when no job runs or waits.
        """
        return self._engine.is_idle

    @property
    def background_progress(self) -> RunProgress | None:
        """
        Progress of the running background job.

        Returns
        -------
        RunProgress | None
            Titled with the file being recognized; ``None`` while no background job runs.
        """
        job: InferenceJob | None = self._running_background_job()
        if job is None:
            return None
        return RunProgress(
            title=f"{job.purpose.title}: {job.frame_keys[0].path.name}",
            processed_count=job.control.processed_count,
            total_count=len(job.frame_keys),
        )

    @property
    def background_key(self) -> FrameKey | None:
        """
        Picture the background is about to hand back.

        Returns
        -------
        FrameKey | None
            ``None`` while no background job runs.
        """
        job: InferenceJob | None = self._running_background_job()
        if job is None:
            return None
        remaining: tuple[FrameKey, ...] = job.remaining_keys
        return remaining[0] if remaining else None

    @property
    def background_pause_reason(self) -> str | None:
        """
        Error message that paused automatic inference.

        Returns
        -------
        str | None
            Message of the model error until the user acts; None while not paused.
        """
        return self._planner.pause_reason

    @property
    def failed_pictures(self) -> tuple[FailedPicture, ...]:
        """
        Pictures the model failed on in the last job the user asked for.

        Returns
        -------
        tuple[FailedPicture, ...]
            Empty while such a job runs and when it recognized every readable picture.
        """
        return self._working.failed_pictures

    @property
    def unreadable_keys(self) -> tuple[FrameKey, ...]:
        """
        Pictures the last job the user asked for could not read.

        Returns
        -------
        tuple[FrameKey, ...]
            Empty while such a job runs, when it read every picture and when an error ended it.
        """
        return self._working.unreadable_keys

    @property
    def run_failure(self) -> str | None:
        """
        Error that ended the last job the user asked for.

        Returns
        -------
        str | None
            ``None`` while such a job runs and when it reached its end or was stopped.
        """
        return self._working.run_failure

    @property
    def access_repository(self) -> str | None:
        """
        Repository the user is asked to log in to Hugging Face for, so recognition can go on.

        Returns
        -------
        str | None
            ``None`` while nothing waits for a login or the user declined.
        """
        return self._access_wait.asked_repository

    @property
    def is_following_playback(self) -> bool:
        """
        Whether automatic inference recognizes the frames ahead of the playing video.

        Returns
        -------
        bool
            True while the shown video plays with automatic inference on and the selected model can run in the
            background on it.
        """
        item: MediaItem | None = self._working.current_item
        if not self._settings.is_auto_inference or not self._working.is_playing or item is None or not item.is_video:
            return False
        model: RecognitionModel = self._current_model()
        if model.is_sequential or self._planner.is_paused or self._planner.is_pinned:
            return False
        if model.prompt_mode.is_class_list_needed and not self._workbench.classes:
            return False
        return self._prompts.background_prompt(model) is not None

    def run_current(self, is_skipping_approved: bool) -> ActionReply:
        """
        Recognize the shown image or video frame with the chosen model, even when it has a result.

        Parameters
        ----------
        is_skipping_approved : bool
            Whether the user approved leaving out classes the model cannot query.

        Returns
        -------
        ActionReply
            Started, refused, or waiting for approval.
        """
        current: FrameKey | None = self._working.current_key
        if current is None:
            return ActionReply.rejected("Open an image or a video first.")
        return self.start(JobPurpose.RUN_CURRENT, (current,), is_skipping_approved)

    def run_all(self, is_skipping_approved: bool, start_frame: int | None = None) -> ActionReply:
        """
        Recognize every picture of the open media lacking an up-to-date result of the chosen model.

        The shown media comes first, from the shown frame on, and the other media follow in list order.

        Parameters
        ----------
        is_skipping_approved : bool
            Whether the user approved leaving out classes the model cannot query.
        start_frame : int | None, optional
            Frame of the shown video recognized first, so results arrive ahead of playback; the frames before it
            follow. From the shown frame when absent.

        Returns
        -------
        ActionReply
            Started, refused, or waiting for approval.
        """
        if not self._working.media:
            return ActionReply.rejected("Open images or videos first.")
        pending: tuple[FrameKey, ...] = self._read_model.pending_keys(
            self._current_model().profile(), self._working.media.values()
        )
        if not pending:
            if self._is_mark_missing(self._current_model(), self._expected_keys()):
                return self._mark_refusal(self._current_model())
            return ActionReply.rejected("Every picture is up to date with the chosen model.")
        ordered: tuple[FrameKey, ...] = self._working.ordered_from_shown(pending, start_frame)
        return self.start(JobPurpose.RUN_ALL, ordered, is_skipping_approved)

    def update_outdated(self, is_skipping_approved: bool) -> ActionReply:
        """
        Recognize again the pictures of the shown profile recognized with other classes.

        Parameters
        ----------
        is_skipping_approved : bool
            Whether the user approved leaving out classes the model cannot query.

        Returns
        -------
        ActionReply
            Started, refused, or waiting for approval.
        """
        catalog: ResultCatalog | None = self._read_model.shown_catalog()
        profile: ModelProfile | None = self._working.shown_profile
        if catalog is None or profile is None:
            return ActionReply.rejected("No results are shown.")
        outdated: tuple[FrameKey, ...] = tuple(
            self._read_model.outdated_keys(profile, self._read_model.recognized_keys(catalog))
        )
        if not outdated:
            return ActionReply.rejected("No outdated pictures to update.")
        if profile != self._current_model().profile():
            return ActionReply.rejected(
                f"The outdated pictures were inferred with {profile.label} ({profile.options_text}); "
                + "choose these model settings to update them."
            )
        return self.start(JobPurpose.UPDATE_OUTDATED, outdated, is_skipping_approved)

    def cancel(self) -> None:
        """
        Stop every inference after its current mini-batch and turn automatic inference off.

        Results of finished mini-batches are kept; nothing is inferred again until the user asks for it.
        """
        self._working.requested_key = None
        if self._settings.is_auto_inference:
            self._settings.is_auto_inference = False
            self._session.save()
        self._engine.cancel()
        self._notifier.changed(WorkspaceTopic.STATE)

    def resume_after_access(self) -> None:
        """
        Go on once the user logged in to Hugging Face: start the job they asked for again, or else the background.

        The job is built again from the shown picture, classes, media and model settings of now, as they may have
        changed since it stopped.
        """
        purpose: JobPurpose | None = self._access_wait.release()
        self._planner.resume()
        match None if self.is_busy else purpose:
            case None | JobPurpose.BACKGROUND:
                self.continue_background()
            case JobPurpose.RUN_CURRENT:
                self._report_unstarted(self.run_current(False))
            case JobPurpose.RUN_ALL:
                self._report_unstarted(self.run_all(False))
            case JobPurpose.UPDATE_OUTDATED:
                self._report_unstarted(self.update_outdated(False))
        self._notifier.changed(WorkspaceTopic.STATE)

    def decline_access(self) -> None:
        """Leave the background paused without asking to log in again, until the user retries or switches models."""
        self._access_wait.decline()
        self._notifier.changed(WorkspaceTopic.STATE)

    def retry_background(self) -> None:
        """Resume automatic inference paused by a model error, retrying failed pictures."""
        _ = self._access_wait.release()
        self._planner.forget_failures()
        self.resume_background()
        self._notifier.changed(WorkspaceTopic.STATE)

    def start(self, purpose: JobPurpose, frame_keys: tuple[FrameKey, ...], is_skipping_approved: bool) -> ActionReply:
        """
        Start a foreground job with the chosen model.

        Parameters
        ----------
        purpose : JobPurpose
            Why the job runs.
        frame_keys : tuple[FrameKey, ...]
            Pictures to recognize; a sequential model receives every frame of their videos in order.
        is_skipping_approved : bool
            Whether the user approved leaving out classes the model cannot query.

        Returns
        -------
        ActionReply
            Started, refused, or waiting for approval.
        """
        if self.is_busy:
            return ActionReply.rejected("An inference is already running.")
        model: RecognitionModel = self._current_model()
        if model.prompt_mode.is_class_list_needed and not self._workbench.classes:
            return ActionReply.rejected("Add at least one class before running inference.")
        if model.is_sequential:
            frame_keys = self._sequential_keys(frame_keys)
        if self._is_mark_missing(model, frame_keys):
            return self._mark_refusal(model)
        preparation: PromptPreparation = self._prompts.prepare(model, is_skipping_approved)
        if preparation.prompt is None:
            if preparation.unapproved_class_names:
                return ActionReply.needing_approval(model.preset.label, preparation.unapproved_class_names)
            return ActionReply.rejected(preparation.issue)
        job: InferenceJob = InferenceJob(
            purpose=purpose,
            model=model,
            prompt=preparation.prompt,
            frame_keys=frame_keys,
            media=dict(self._working.media),
            file_stamps=dict(self._working.file_stamps),
        )
        _ = self._access_wait.release()
        self._planner.unpin()
        self._planner.resume()
        self._profiles.switch_to(job.profile)
        self._working.failed_pictures = ()
        self._working.unreadable_keys = ()
        self._working.run_failure = None
        self._working.progress = RunProgress(title=purpose.title, processed_count=0, total_count=len(frame_keys))
        self._engine.submit(job)
        return ActionReply.done()

    def _expected_keys(self) -> Iterator[FrameKey]:
        for item in self._working.media.values():
            yield from self._read_model.expected_keys(item)

    def _is_mark_missing(self, model: RecognitionModel, frame_keys: Iterable[FrameKey]) -> bool:
        """Whether the model segments marked objects only and none is marked for these pictures."""
        return model.prompt_mode is PromptMode.MARKS and not any(
            self._workbench.picture_board.prompts.relevant_to(key, model.is_sequential).marks for key in frame_keys
        )

    @staticmethod
    def _mark_refusal(model: RecognitionModel) -> ActionReply:
        return ActionReply.rejected(
            f"{model.preset.label} segments the objects you mark: choose Objects in the drawing bar and a class, "
            + "then click on an object or drag a box around it in the viewer."
        )

    def interrupt_background(self) -> None:
        """Ask a running background job to yield after its current mini-batch."""
        self._engine.interrupt_background()

    def stop_jobs_of(self, profiles: Collection[ModelProfile]) -> None:
        """
        Stop the jobs recognizing with some profiles after their current mini-batch, e.g. before their results go.

        Parameters
        ----------
        profiles : Collection[ModelProfile]
            Profiles whose jobs stop.
        """
        self._engine.stop_jobs_of(profiles)

    def restart_background(self) -> None:
        """Interrupt the running background job and plan the background again, e.g. after the settings changed."""
        self._engine.interrupt_background()
        self.resume_background()

    def resume_background(self) -> None:
        """
        Resume the background and start its next job, if any.

        A pause waiting for a Hugging Face login lasts while the chosen model still needs those weights.
        """
        repository: str | None = self._access_wait.repository
        if repository is not None and repository in self._current_model().downloaded_weights_paths:
            return
        _ = self._access_wait.release()
        self._planner.resume()
        self.continue_background()

    def prioritize_shown(self) -> None:
        """
        Let the shown picture be recognized soon, then continue in the background.

        The running background job yields when the shown picture needs recognition and is not coming soon.
        """
        job: InferenceJob | None = self._running_background_job()
        current: FrameKey | None = self._working.current_key
        if job is not None and current is not None:
            upcoming: tuple[FrameKey, ...] = job.remaining_keys[: job.model.batch_size * 2]
            is_current_pending: bool = not self._read_model.up_to_date_check(job.profile)(current)
            is_expected: bool = current in self._read_model.expected_keys(self._working.media[current.path])
            if is_current_pending and is_expected and current not in upcoming:
                self._engine.interrupt_background()
        self.resume_background()

    def continue_background(self) -> None:
        """Start the next background job when the engine is idle and something needs recognition."""
        if self.is_busy or not self._engine.is_idle:
            return
        model: RecognitionModel = self._current_model()
        current: FrameKey | None = self._working.current_key
        if current is None or (model.prompt_mode.is_class_list_needed and not self._workbench.classes):
            return
        profile: ModelProfile = model.profile()
        is_settled: Callable[[FrameKey], bool] = self._read_model.settled_check(profile)
        keys: tuple[FrameKey, ...] = self._requested_keys(is_settled)
        if not keys and self._settings.is_auto_inference:
            keys = self._planner.next_keys(
                profile,
                self._settings.inference_mode,
                current,
                tuple(self._working.media.values()),
                self._read_model.expected_keys,
                is_settled,
                self._working.is_playing,
            )
        if not keys:
            return
        prompt: LabeledPrompt | None = self._prompts.background_prompt(model)
        if prompt is None:
            return
        job: InferenceJob = InferenceJob(
            purpose=JobPurpose.BACKGROUND,
            model=model,
            prompt=prompt,
            frame_keys=keys,
            media=dict(self._working.media),
            file_stamps=dict(self._working.file_stamps),
        )
        if self._engine.is_accepting(job):
            self._engine.submit(job)
            self._profiles.switch_to(profile)

    def stop(self) -> None:
        """Cancel every job and ask the worker to quit after the current mini-batch, without waiting."""
        self._engine.stop()

    def join(self, timeout_seconds: float) -> bool:
        """
        Wait until the worker has quit; the only method safe to call from a thread other than the owner.

        Parameters
        ----------
        timeout_seconds : float
            Longest wait; a worker still busy afterwards is left behind.

        Returns
        -------
        bool
            Whether the worker has quit.
        """
        return self._engine.join(timeout_seconds)

    def _apply_idle_unload(self) -> None:
        minutes: int | None = self._idle_unload_minutes
        self._engine.unload_when_idle(None if minutes is None else minutes * 60.0)

    def _report_unstarted(self, reply: ActionReply) -> None:
        if reply.status is ActionStatus.DONE:
            return
        self._notifier.inform(reply.message)
        self.continue_background()

    def _running_background_job(self) -> InferenceJob | None:
        job: InferenceJob | None = self._engine.running_job
        return None if job is None or job.purpose.is_foreground else job

    def _requested_keys(self, is_settled: Callable[[FrameKey], bool]) -> tuple[FrameKey, ...]:
        requested: FrameKey | None = self._working.requested_key
        self._working.requested_key = None
        if requested is None or requested.path not in self._working.media or self._planner.is_paused:
            return ()
        return () if is_settled(requested) else (requested,)

    def _sequential_keys(self, frame_keys: tuple[FrameKey, ...]) -> tuple[FrameKey, ...]:
        ordered: list[FrameKey] = []
        for path in dict.fromkeys(key.path for key in frame_keys):
            item: MediaItem = self._working.media[path]
            if not item.is_video:
                ordered.append(item.key_at(None))
                continue
            keys: set[FrameKey] = {
                *self._read_model.expected_keys(item),
                *self._workbench.picture_board.prompts.marked_keys(path),
            }
            keys.update(key for key in frame_keys if key.path == path)
            ordered.extend(sorted(keys, key=lambda key: key.sort_key()))
        return tuple(ordered)
