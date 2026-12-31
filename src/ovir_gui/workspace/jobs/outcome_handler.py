from collections.abc import Callable, Sequence

from ...inference import ModelProfile, RecognitionOutcome, WeightsAccessError
from ...media import FrameKey, MediaStamp
from ...prompting import PromptChange, PromptSignature
from ...result_library import ResultLibrary
from ...storage import ResultsSnapshot
from ...wording import CountedNoun
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from ..result_read_model import ResultReadModel
from ..scheduling.deferred_saver import DeferredSaver
from ..working_state import WorkingState
from .access_wait import WeightsAccessWait
from .background_planner import BackgroundPlanner
from .failed_picture import FailedPicture
from .inference import InferenceJob
from .progress import RunProgress
from .purpose import JobPurpose
from .summary import JobSummary


class InferenceOutcomeHandler:
    """
    ``InferenceListener`` of the workspace.

    It stores what the ``InferenceEngine`` recognized, reports the progress and the end of every job, and continues in
    the background once a job ended.
    """

    def __init__(
        self,
        working: WorkingState,
        library: ResultLibrary,
        read_model: ResultReadModel,
        planner: BackgroundPlanner,
        access_wait: WeightsAccessWait,
        notifier: StatusNotifier,
        results_saver: DeferredSaver[ResultsSnapshot],
        is_worker_idle: Callable[[], bool],
        continue_background: Callable[[], None],
    ) -> None:
        """
        Connect the handler to what the outcomes change.

        Parameters
        ----------
        working : WorkingState
            Shown picture, open media and progress of the foreground job.
        library : ResultLibrary
            Results receiving every recognized picture.
        read_model : ResultReadModel
            What the classes and drawings query now, telling whether a failure still says anything.
        planner : BackgroundPlanner
            Background state, remembering failures and pauses.
        access_wait : WeightsAccessWait
            Recognition waiting for the user to log in to Hugging Face.
        notifier : StatusNotifier
            Views told about the jobs.
        results_saver : DeferredSaver[ResultsSnapshot]
            Saver of the results after every change.
        is_worker_idle : Callable[[], bool]
            Whether the inference worker has nothing to do, so the activity message can be cleared.
        continue_background : Callable[[], None]
            Starts the next background job, if any.
        """
        self._working: WorkingState = working
        self._library: ResultLibrary = library
        self._read_model: ResultReadModel = read_model
        self._planner: BackgroundPlanner = planner
        self._access_wait: WeightsAccessWait = access_wait
        self._notifier: StatusNotifier = notifier
        self._results_saver: DeferredSaver[ResultsSnapshot] = results_saver
        self._is_worker_idle: Callable[[], bool] = is_worker_idle
        self._continue_background: Callable[[], None] = continue_background

    def on_busy_changed(self, is_busy: bool) -> None:
        """
        Follow the foreground jobs of the engine.

        Parameters
        ----------
        is_busy : bool
            Whether a foreground job is requested or running.
        """
        if not is_busy:
            self._working.progress = None
            self._clear_activity_when_idle()
        self._notifier.changed(WorkspaceTopic.STATE)

    def on_activity(self, message: str) -> None:
        """
        Show what the worker is doing.

        Parameters
        ----------
        message : str
            Progress message.
        """
        self._notifier.show_activity(message)
        self._notifier.changed(WorkspaceTopic.STATE)

    def on_recognized(
        self,
        job: InferenceJob,
        frame_keys: tuple[FrameKey, ...],
        media_stamps: tuple[MediaStamp, ...],
        outcome: RecognitionOutcome,
    ) -> None:
        """
        Store the results of one mini-batch, unless the results of its profile were removed since the job started.

        Parameters
        ----------
        job : InferenceJob
            Job of the mini-batch.
        frame_keys : tuple[FrameKey, ...]
            Pictures in the order of the results.
        media_stamps : tuple[MediaStamp, ...]
            Stamp the media file of each picture had when the picture was read.
        outcome : RecognitionOutcome
            Results and timing.
        """
        profile: ModelProfile = job.profile
        if profile not in self._library:
            return
        # The worker may read a replaced file before the watch of the open files does; its result is not outdated.
        self._working.file_stamps.update(
            (frame_key.path, media_stamp) for frame_key, media_stamp in zip(frame_keys, media_stamps, strict=True)
        )
        seconds_per_picture: float = outcome.inference_seconds / max(1, len(frame_keys))
        for frame_key, result, media_stamp in zip(frame_keys, outcome.results, media_stamps, strict=True):
            self._library.record(
                profile, frame_key, result, job.prompt.signature_of(frame_key), media_stamp, seconds_per_picture
            )
        self._results_saver.schedule()
        if profile == self._working.shown_profile and any(key.path in self._working.media for key in frame_keys):
            self._notifier.changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)
        else:
            self._notifier.changed(WorkspaceTopic.STATE)

    def on_progressed(self, job: InferenceJob) -> None:
        """
        Show the progress of a foreground job.

        Parameters
        ----------
        job : InferenceJob
            Running job.
        """
        if not job.purpose.is_foreground:
            return
        self._working.progress = RunProgress(
            title=job.purpose.title,
            processed_count=job.control.processed_count,
            total_count=len(job.frame_keys),
        )
        self._notifier.changed(WorkspaceTopic.STATE)

    def on_batch_reduced(self, job: InferenceJob, batch_size: int) -> None:
        """
        Tell the user that the GPU ran out of memory and fewer pictures are recognized at a time.

        Parameters
        ----------
        job : InferenceJob
            Job going on with smaller mini-batches.
        batch_size : int
            Pictures per mini-batch that fit.
        """
        noun: str = "picture" if batch_size == 1 else "pictures"
        self._notifier.inform(
            f"GPU memory ran out; recognizing {batch_size} {noun} at a time instead of {job.model.batch_size}.",
            is_warning=True,
        )

    def on_finished(self, job: InferenceJob, summary: JobSummary) -> None:
        """
        Report an ended job and continue in the background.

        A foreground job that recognized nothing because the model failed is reported as failed. Failures of a
        background job asked to stop are not told, as the user has moved on, e.g. to another model.

        Parameters
        ----------
        job : InferenceJob
            Ended job.
        summary : JobSummary
            Counts and how it ended.
        """
        self._record_failures(job, summary.unreadable_keys)
        self._record_failed(job, summary.failed_pictures)
        if job.purpose.is_foreground:
            self._working.unreadable_keys = summary.unreadable_keys
        notes: list[str] = []
        if summary.unreadable_keys:
            notes.append(f"{len(summary.unreadable_keys)} unreadable skipped")
        if summary.failed_pictures:
            notes.append(self._failed_note(summary.failed_pictures))
        note: str = f" ({'; '.join(notes)})" if notes else ""
        match job.purpose:
            case JobPurpose.BACKGROUND:
                if summary.failed_pictures and not job.control.is_stop_requested:
                    self._notifier.inform(
                        f"{job.purpose.title}: {self._failed_note(summary.failed_pictures)}.", is_warning=True
                    )
            case _ if summary.failed_pictures and not summary.recognized_count:
                self._notifier.alert(f"{job.purpose.title} failed", summary.failed_pictures[0].text)
            case JobPurpose.RUN_CURRENT:
                self._notifier.inform(
                    f"Done{note}." if summary.recognized_count else f"Nothing inferred{note}.",
                    is_warning=bool(notes),
                )
            case JobPurpose.RUN_ALL | JobPurpose.UPDATE_OUTDATED:
                verb: str = "stopped after" if summary.is_cancelled else "inferred"
                pictures: str = CountedNoun("picture").format_count(summary.recognized_count)
                self._notifier.inform(
                    f"{job.purpose.title} {verb} {pictures}{note}.",
                    is_warning=bool(notes),
                )
        self._clear_activity_when_idle()
        self._notifier.changed(WorkspaceTopic.STATE)
        self._continue_background()

    def on_failed(self, job: InferenceJob, message: str, failed_pictures: tuple[FailedPicture, ...]) -> None:
        """
        Report a job stopped by an error and pause the background, which would fail likewise.

        The failure of a background job asked to stop is left out: the user has moved on, e.g. to another model, whose
        recognition goes on.

        Parameters
        ----------
        job : InferenceJob
            Failed job.
        message : str
            Error message.
        failed_pictures : tuple[FailedPicture, ...]
            Pictures the model failed on until then.
        """
        self._record_failed(job, failed_pictures)
        self._clear_activity_when_idle()
        if job.purpose.is_foreground:
            self._working.run_failure = message
            self._planner.pause(message)
            self._notifier.alert(f"{job.purpose.title} failed", message)
        elif not job.control.is_stop_requested:
            self._planner.pause(message)
            self._notifier.inform(f"Background inference paused: {message}", is_warning=True)
        self._notifier.changed(WorkspaceTopic.STATE)
        self._continue_background()

    def on_access_needed(self, job: InferenceJob, error: WeightsAccessError) -> None:
        """
        Pause the background and ask the user to log in to Hugging Face, keeping what they asked for to run it again.

        A job asked to stop needs no login any more.

        Parameters
        ----------
        job : InferenceJob
            Job stopped before loading its model.
        error : WeightsAccessError
            Repository whose weights need a login or the owner's approval, and what they need.
        """
        self._clear_activity_when_idle()
        if job.control.is_stop_requested:
            self._continue_background()
        else:
            self._planner.pause(str(error))
            self._access_wait.hold(error.repository, job.purpose if job.purpose.is_foreground else None)
        self._notifier.changed(WorkspaceTopic.STATE)

    def _record_failed(self, job: InferenceJob, failed_pictures: tuple[FailedPicture, ...]) -> None:
        self._record_failures(job, [picture.frame_key for picture in failed_pictures])
        if job.purpose.is_foreground:
            self._working.failed_pictures = failed_pictures

    def _record_failures(self, job: InferenceJob, frame_keys: Sequence[FrameKey]) -> None:
        # A picture whose file, classes or drawings changed while the job ran may be recognized now.
        if not frame_keys:
            return
        current_of: Callable[[FrameKey], PromptSignature] = self._read_model.signature_for(job.profile)
        lasting: list[FrameKey] = [
            frame_key
            for frame_key in frame_keys
            if self._working.media.get(frame_key.path) is job.media.get(frame_key.path)
            and self._working.file_stamps.get(frame_key.path) == job.file_stamps.get(frame_key.path)
            and PromptChange.between(
                job.prompt.signature_of(frame_key), current_of(frame_key).for_query_kinds(job.profile.query_kinds)
            ).is_unchanged
        ]
        if lasting:
            self._planner.record_failures(job.profile, lasting)

    @staticmethod
    def _failed_note(failed_pictures: tuple[FailedPicture, ...]) -> str:
        first: FailedPicture = failed_pictures[0]
        if len(failed_pictures) == 1:
            return f"the model failed on {first.text}"
        return f"the model failed on {len(failed_pictures)} pictures, first {first.text}"

    def _clear_activity_when_idle(self) -> None:
        if self._is_worker_idle():
            self._notifier.clear_activity()
