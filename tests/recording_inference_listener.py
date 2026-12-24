from dataclasses import dataclass, field

from ovir_gui.inference import RecognitionOutcome, WeightsAccessError
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.workspace import FailedPicture, InferenceJob, JobSummary


@dataclass
class RecordingInferenceListener:
    """
    Inference listener keeping what the engine reports, for tests driving an ``InferenceEngine`` directly.

    Attributes
    ----------
    recognized_keys : list[FrameKey]
        Recognized pictures in the order they were reported.
    summaries : list[JobSummary]
        Summaries of the jobs that finished.
    failures : list[str]
        Messages of the jobs that failed.
    failed_pictures : tuple[FailedPicture, ...]
        Pictures the model failed on in the job that failed last.
    reduced_batch_sizes : list[int]
        Mini-batch sizes the jobs went on with after the GPU ran out of memory, in the order they were reported.
    """

    recognized_keys: list[FrameKey] = field(default_factory=list[FrameKey])
    summaries: list[JobSummary] = field(default_factory=list[JobSummary])
    failures: list[str] = field(default_factory=list[str])
    failed_pictures: tuple[FailedPicture, ...] = ()
    reduced_batch_sizes: list[int] = field(default_factory=list[int])

    @property
    def is_ended(self) -> bool:
        """
        Whether a job finished or failed.

        Returns
        -------
        bool
            True once a summary or a failure was reported.
        """
        return bool(self.summaries or self.failures)

    def on_busy_changed(self, is_busy: bool) -> None:
        """
        Ignore the busy state.

        Parameters
        ----------
        is_busy : bool
            Whether a foreground job is requested or running now.
        """

    def on_activity(self, message: str) -> None:
        """
        Ignore activity messages.

        Parameters
        ----------
        message : str
            What the worker started.
        """

    def on_recognized(
        self,
        job: InferenceJob,
        frame_keys: tuple[FrameKey, ...],
        media_stamps: tuple[MediaStamp, ...],
        outcome: RecognitionOutcome,
    ) -> None:
        """
        Keep the recognized pictures.

        Parameters
        ----------
        job : InferenceJob
            Job the mini-batch belongs to.
        frame_keys : tuple[FrameKey, ...]
            Pictures of the mini-batch.
        media_stamps : tuple[MediaStamp, ...]
            Stamps of their media files.
        outcome : RecognitionOutcome
            Results and timing.
        """
        self.recognized_keys.extend(frame_keys)

    def on_progressed(self, job: InferenceJob) -> None:
        """
        Ignore progress.

        Parameters
        ----------
        job : InferenceJob
            Job that handed back more pictures.
        """

    def on_batch_reduced(self, job: InferenceJob, batch_size: int) -> None:
        """
        Keep the reduced mini-batch size.

        Parameters
        ----------
        job : InferenceJob
            Job going on with smaller mini-batches.
        batch_size : int
            Pictures per mini-batch that fit.
        """
        self.reduced_batch_sizes.append(batch_size)

    def on_finished(self, job: InferenceJob, summary: JobSummary) -> None:
        """
        Keep the summary.

        Parameters
        ----------
        job : InferenceJob
            Job that ended.
        summary : JobSummary
            How it ended.
        """
        self.summaries.append(summary)

    def on_failed(self, job: InferenceJob, message: str, failed_pictures: tuple[FailedPicture, ...]) -> None:
        """
        Keep the failure message.

        Parameters
        ----------
        job : InferenceJob
            Job that failed.
        message : str
            What went wrong.
        failed_pictures : tuple[FailedPicture, ...]
            Pictures the model failed on until then.
        """
        self.failures.append(message)
        self.failed_pictures = failed_pictures

    def on_access_needed(self, job: InferenceJob, error: WeightsAccessError) -> None:
        """
        Keep the access error as a failure.

        Parameters
        ----------
        job : InferenceJob
            Job held back.
        error : WeightsAccessError
            Why the weights cannot be downloaded.
        """
        self.failures.append(str(error))
