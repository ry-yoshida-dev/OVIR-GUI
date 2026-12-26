from typing import Protocol

from ...inference import RecognitionOutcome, WeightsAccessError
from ...media import FrameKey, MediaStamp
from .failed_picture import FailedPicture
from .inference import InferenceJob
from .summary import JobSummary


class InferenceListener(Protocol):
    """Receiver of what the ``InferenceEngine`` reports, always called on the owning thread."""

    def on_busy_changed(self, is_busy: bool) -> None:
        """
        Follow whether a foreground job is requested or has ended.

        Parameters
        ----------
        is_busy : bool
            Whether a foreground job is requested or running now.
        """
        ...

    def on_activity(self, message: str) -> None:
        """
        Show what the worker started.

        Parameters
        ----------
        message : str
            E.g. the model being loaded.
        """
        ...

    def on_recognized(
        self,
        job: InferenceJob,
        frame_keys: tuple[FrameKey, ...],
        media_stamps: tuple[MediaStamp, ...],
        outcome: RecognitionOutcome,
    ) -> None:
        """
        Receive the results of a mini-batch.

        Parameters
        ----------
        job : InferenceJob
            Job the mini-batch belongs to.
        frame_keys : tuple[FrameKey, ...]
            Pictures of the mini-batch, in the order of ``outcome.results``.
        media_stamps : tuple[MediaStamp, ...]
            Stamp the media file of each picture had when the picture was read.
        outcome : RecognitionOutcome
            Results and timing.
        """
        ...

    def on_progressed(self, job: InferenceJob) -> None:
        """
        Follow a job that handed back more pictures.

        Parameters
        ----------
        job : InferenceJob
            Running job; its control tells how many pictures are done.
        """
        ...

    def on_batch_reduced(self, job: InferenceJob, batch_size: int) -> None:
        """
        Receive that the GPU ran out of memory and a job now recognizes fewer pictures at a time.

        Parameters
        ----------
        job : InferenceJob
            Job going on with smaller mini-batches; its model still tells the batch size it asked for.
        batch_size : int
            Pictures per mini-batch that fit.
        """
        ...

    def on_finished(self, job: InferenceJob, summary: JobSummary) -> None:
        """
        Receive the end of a job, completed or not.

        Parameters
        ----------
        job : InferenceJob
            Ended job.
        summary : JobSummary
            Counts and how it ended.
        """
        ...

    def on_failed(self, job: InferenceJob, message: str, failed_pictures: tuple[FailedPicture, ...]) -> None:
        """
        Receive the error that stopped a job.

        Parameters
        ----------
        job : InferenceJob
            Failed job.
        message : str
            Error, with the picture it happened on if any.
        failed_pictures : tuple[FailedPicture, ...]
            Pictures the model failed on until then.
        """
        ...

    def on_access_needed(self, job: InferenceJob, error: WeightsAccessError) -> None:
        """
        Receive that the Hugging Face account may not download the weights of a job yet.

        The job stopped before loading the model and recognized nothing.

        Parameters
        ----------
        job : InferenceJob
            Stopped job.
        error : WeightsAccessError
            Repository whose weights need a login or the owner's approval, and what they need.
        """
        ...
