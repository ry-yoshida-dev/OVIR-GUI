import faulthandler
import logging
import tempfile
from collections.abc import Collection
from functools import partial
from queue import Empty, SimpleQueue
from threading import Thread
from typing import ClassVar

from PIL import Image

from ...inference import (
    DeviceMemoryError,
    ModelProfile,
    RecognitionModel,
    RecognitionOutcome,
    RecognizerSession,
    WeightsAccessError,
)
from ...media import FrameKey, KeyedPicture, MediaStamp, PictureLoader, PicturePrefetcher
from ..scheduling.task_scheduler import TaskScheduler
from .failed_picture import FailedPicture
from .inference import InferenceJob
from .listener import InferenceListener
from .summary import JobSummary
from .worker_signal import WorkerSignal

LOGGER: logging.Logger = logging.getLogger(__name__)


class InferenceEngine:
    """
    Runs recognition jobs on one worker thread, foreground jobs first and background jobs in between.

    The engine is used from the thread owning the workspace; its worker hands outcomes back through the
    ``TaskScheduler``. A foreground job (one the user asked for) runs one at a time and makes the engine busy from its
    request until it ends. A background job never makes the engine busy and always yields: it is refused while a
    foreground job is requested, and a foreground job requested while it runs interrupts it after the current
    mini-batch and starts right after. Jobs are processed in mini-batches of the model's batch size; results are
    reported per mini-batch, so a long video fills in as it is recognized. The pictures of up to
    ``PREFETCHED_BATCH_COUNT`` mini-batches are decoded ahead on a thread of their own while a mini-batch is recognized,
    so the model does not wait for them; that thread ends with the job. A job whose model needs weights the Hugging
    Face account may not download yet stops before loading it and is reported apart from failures. With an idle time
    set, the worker unloads the model once no job came for that long, handing its GPU memory back; the next job loads it
    again.

    When the GPU runs out of memory, the same pictures are recognized again in mini-batches half as large, down to one
    picture. The size that fits is reported once and kept, with the prefetcher shrunk to match, for the rest of the job
    and for later jobs of the same model, batch size and picture size limit, so background jobs do not run out of memory
    again one after another.

    A picture the model fails on, or that does not fit the GPU even alone, is left out and reported with the end of the
    job; the pictures of a failed mini-batch are recognized again one by one to find it. A model that failed on
    ``FAILURE_LIMIT`` pictures without recognizing any is taken as broken and fails the job, as does one that does not
    load. Once it recognized a picture, also in an earlier job, the pictures are taken to be at fault and left out,
    until ``PROVEN_FAILURE_LIMIT`` fail one after another, as after the GPU broke down. Pictures too large for the GPU
    tell nothing about the model and are not counted. The count goes on across background jobs of the same model, which
    may hold a single picture each.

    Call ``stop`` and then ``join`` before the application quits.
    """

    STALL_WARNING_SECONDS: ClassVar[float] = 30.0
    PREFETCHED_BATCH_COUNT: ClassVar[int] = 2
    FAILURE_LIMIT: ClassVar[int] = 3
    PROVEN_FAILURE_LIMIT: ClassVar[int] = 50

    def __init__(
        self, scheduler: TaskScheduler, listener: InferenceListener, session: RecognizerSession | None = None
    ) -> None:
        """
        Start the worker thread, which waits for jobs.

        Parameters
        ----------
        scheduler : TaskScheduler
            Thread receiving the outcomes.
        listener : InferenceListener
            Receiver of the outcomes.
        session : RecognizerSession | None, optional
            Session keeping the loaded model; a new one by default.
        """
        self._scheduler: TaskScheduler = scheduler
        self._listener: InferenceListener = listener
        self._session: RecognizerSession = session or RecognizerSession()
        self._running_job: InferenceJob | None = None
        self._foreground_job: InferenceJob | None = None
        self._is_stopped: bool = False
        self._idle_unload_seconds: float | None = None
        self._inbox: SimpleQueue[InferenceJob | WorkerSignal | None] = SimpleQueue()
        # Used by the worker thread only.
        self._fitting_batch_sizes: dict[tuple[tuple[str, ...], int, int | None], int] = {}
        self._judged_model: tuple[str, ...] | None = None
        self._is_model_proven: bool = False
        self._failure_count: int = 0
        self._thread: Thread = Thread(target=self._work, name="inference-worker", daemon=True)
        self._thread.start()

    @property
    def is_busy(self) -> bool:
        """
        Whether a foreground job is requested or running.

        Returns
        -------
        bool
            True from a foreground request until it ends.
        """
        return self._foreground_job is not None

    @property
    def is_idle(self) -> bool:
        """
        Whether the worker has nothing to do.

        Returns
        -------
        bool
            True when no job runs or waits.
        """
        return self._running_job is None and self._foreground_job is None

    @property
    def running_job(self) -> InferenceJob | None:
        """
        Job the worker is processing.

        Returns
        -------
        InferenceJob | None
            ``None`` while the worker is idle.
        """
        return self._running_job

    def unload_when_idle(self, idle_seconds: float | None) -> None:
        """
        Set how long the worker waits for a job before unloading the model.

        Parameters
        ----------
        idle_seconds : float | None
            Time without a job before unloading, counted from the end of the last job or from now when the worker is
            idle; ``None`` keeps the model loaded.
        """
        self._idle_unload_seconds = idle_seconds
        self._inbox.put(WorkerSignal.WAKE)

    def is_accepting(self, job: InferenceJob) -> bool:
        """
        Whether ``submit`` would start or queue a job.

        Parameters
        ----------
        job : InferenceJob
            Job to run.

        Returns
        -------
        bool
            False once stopped, for a foreground job while another foreground job exists, and for a background job
            while another job runs or waits.
        """
        if self._is_stopped:
            return False
        if job.purpose.is_foreground:
            return self._foreground_job is None
        return self._running_job is None and self._foreground_job is None

    def submit(self, job: InferenceJob) -> None:
        """
        Request a job; a background job is ignored while another job runs or waits, and every job once stopped.

        Parameters
        ----------
        job : InferenceJob
            Job to run.

        Raises
        ------
        RuntimeError
            If a foreground job is requested while another foreground job exists.
        """
        if self._is_stopped:
            return
        if not job.purpose.is_foreground:
            if self.is_accepting(job):
                self._send(job)
            return
        if self._foreground_job is not None:
            raise RuntimeError("An inference is already running.")
        self._foreground_job = job
        self._listener.on_busy_changed(True)
        if self._running_job is None:
            self._send(job)
        else:
            self._running_job.control.interrupt()

    def interrupt_background(self) -> None:
        """Ask a running background job to yield after its current mini-batch."""
        if self._running_job is not None and not self._running_job.purpose.is_foreground:
            self._running_job.control.interrupt()

    def stop_jobs_of(self, profiles: Collection[ModelProfile]) -> None:
        """
        Stop the running and the waiting job, if any, when they recognize with one of some profiles.

        A background job yields and a foreground job is cancelled, both after the current mini-batch.

        Parameters
        ----------
        profiles : Collection[ModelProfile]
            Profiles whose jobs stop.
        """
        for job in (self._running_job, self._foreground_job):
            if job is None or job.profile not in profiles:
                continue
            if job.purpose.is_foreground:
                job.control.cancel()
            else:
                job.control.interrupt()

    def cancel(self) -> None:
        """
        Cancel the running and the waiting job, if any, after the current mini-batch.

        A running job that has not ended ``STALL_WARNING_SECONDS`` later is stuck inside one mini-batch, where a cancel
        cannot reach; the log then tells where the worker is.
        """
        self._cancel_jobs()
        if self._running_job is not None:
            _ = self._scheduler.call_later(
                self.STALL_WARNING_SECONDS, partial(self._warn_if_still_running, self._running_job)
            )

    def stop(self) -> None:
        """Cancel every job and ask the worker to quit after the current mini-batch, without waiting."""
        if self._is_stopped:
            return
        self._is_stopped = True
        self._cancel_jobs()
        self._inbox.put(None)

    def join(self, timeout_seconds: float) -> bool:
        """
        Wait until the worker has quit; safe to call from any thread once ``stop`` was called.

        Parameters
        ----------
        timeout_seconds : float
            Longest wait; a worker still busy afterwards, e.g. downloading weights, is left behind, as it never keeps
            the process from exiting.

        Returns
        -------
        bool
            Whether the worker has quit.

        Raises
        ------
        RuntimeError
            If ``stop`` was not called first.
        """
        if not self._is_stopped:
            raise RuntimeError("stop must be called before join.")
        self._thread.join(timeout_seconds)
        return not self._thread.is_alive()

    def _cancel_jobs(self) -> None:
        if self._running_job is not None:
            self._running_job.control.cancel()
        if self._foreground_job is not None:
            self._foreground_job.control.cancel()

    def _warn_if_still_running(self, job: InferenceJob) -> None:
        if self._running_job is not job:
            return
        with tempfile.TemporaryFile("w+") as dump:
            faulthandler.dump_traceback(dump, all_threads=True)
            _ = dump.seek(0)
            stacks: str = dump.read()
        LOGGER.warning(
            "%s still runs %s seconds after it was cancelled; the threads, the %s one among them, are at:\n%s",
            job.purpose.title,
            self.STALL_WARNING_SECONDS,
            self._thread.name,
            stacks,
        )

    def _send(self, job: InferenceJob) -> None:
        self._running_job = job
        self._inbox.put(job)

    def _on_activity(self, message: str) -> None:
        self._listener.on_activity(message)

    def _on_recognized(
        self,
        job: InferenceJob,
        frame_keys: tuple[FrameKey, ...],
        media_stamps: tuple[MediaStamp, ...],
        outcome: RecognitionOutcome,
    ) -> None:
        self._listener.on_recognized(job, frame_keys, media_stamps, outcome)

    def _on_progressed(self, job: InferenceJob) -> None:
        self._listener.on_progressed(job)

    def _on_batch_reduced(self, job: InferenceJob, batch_size: int) -> None:
        self._listener.on_batch_reduced(job, batch_size)

    def _on_finished(self, job: InferenceJob, summary: JobSummary) -> None:
        self._end(job)
        self._listener.on_finished(job, summary)

    def _on_failed(self, job: InferenceJob, message: str, failed_pictures: tuple[FailedPicture, ...]) -> None:
        self._end(job)
        self._listener.on_failed(job, message, failed_pictures)

    def _on_access_needed(self, job: InferenceJob, error: WeightsAccessError) -> None:
        self._end(job)
        self._listener.on_access_needed(job, error)

    def _end(self, job: InferenceJob) -> None:
        # The engine is free before the listener hears about the end, so the listener can start the next job.
        if self._running_job is job:
            self._running_job = None
        waiting_job: InferenceJob | None = self._foreground_job
        if waiting_job is job:
            self._foreground_job = None
            self._listener.on_busy_changed(False)
        elif waiting_job is not None and self._running_job is None:
            self._send(waiting_job)

    def _dispatch_activity(self, message: str) -> None:
        self._scheduler.dispatch(partial(self._on_activity, message))

    def _work(self) -> None:
        while True:
            idle_seconds: float | None = self._idle_unload_seconds
            timeout: float | None = None if self._session.loaded_model is None else idle_seconds
            try:
                request: InferenceJob | WorkerSignal | None = self._inbox.get(timeout=timeout)
            except Empty:
                LOGGER.info("Unloading the model after %s seconds without inference.", idle_seconds)
                self._session.unload()
                continue
            if request is None:
                return
            if isinstance(request, InferenceJob):
                self._run(request)

    @staticmethod
    def _batch_key(model: RecognitionModel) -> tuple[tuple[str, ...], int, int | None]:
        return (model.loading_signature(), model.batch_size, model.picture_long_side_limit)

    def _run(self, job: InferenceJob) -> None:
        total_count: int = len(job.frame_keys)
        unreadable_keys: list[FrameKey] = []
        failed_pictures: list[FailedPicture] = []
        batch_keys: list[FrameKey] = []
        batch_images: list[Image.Image] = []
        batch_stamps: list[MediaStamp] = []
        batch_size: int = self._fitting_batch_sizes.get(self._batch_key(job.model), job.model.batch_size)
        if self._judged_model != job.model.loading_signature():
            self._judged_model = job.model.loading_signature()
            self._is_model_proven = False
            self._failure_count = 0
        if job.purpose.is_foreground:
            self._failure_count = 0
        loader: PictureLoader = PictureLoader(dict(job.media))
        pictures: PicturePrefetcher = PicturePrefetcher(
            loader.load(job.frame_keys), batch_size * self.PREFETCHED_BATCH_COUNT
        )
        try:
            for loaded in pictures:
                if job.control.is_stop_requested:
                    break
                picture: Image.Image | Exception = loaded.image_or_error
                if isinstance(picture, Exception) or loaded.media_stamp is None:
                    unreadable_keys.append(loaded.frame_key)
                    job.control.advance(1)
                    continue
                batch_keys.append(loaded.frame_key)
                batch_images.append(picture)
                batch_stamps.append(loaded.media_stamp)
                if len(batch_images) >= batch_size:
                    fitting_size: int | None = self._recognize(
                        job, batch_keys, batch_images, batch_stamps, failed_pictures, batch_size
                    )
                    if fitting_size is None:
                        return
                    if fitting_size < batch_size:
                        batch_size = fitting_size
                        pictures.hold_at_most(batch_size * self.PREFETCHED_BATCH_COUNT)
                    batch_keys, batch_images, batch_stamps = [], [], []
            if (
                batch_images
                and not job.control.is_stop_requested
                and self._recognize(job, batch_keys, batch_images, batch_stamps, failed_pictures, batch_size) is None
            ):
                return
        except Exception as error:
            LOGGER.exception("Reading the pictures of %s failed.", job.purpose.title)
            self._fail(job, self._reason_of(error), failed_pictures)
            return
        finally:
            pictures.close()
        summary: JobSummary = JobSummary(
            recognized_count=job.control.processed_count - len(unreadable_keys) - len(failed_pictures),
            unreadable_keys=tuple(unreadable_keys),
            failed_pictures=tuple(failed_pictures),
            is_cancelled=job.control.is_cancelled and job.control.processed_count < total_count,
        )
        self._scheduler.dispatch(partial(self._on_finished, job, summary))

    def _recognize(
        self,
        job: InferenceJob,
        frame_keys: list[FrameKey],
        images: list[Image.Image],
        media_stamps: list[MediaStamp],
        failed_pictures: list[FailedPicture],
        batch_size: int,
    ) -> int | None:
        """
        Recognize gathered pictures in mini-batches of ``batch_size``, halving it whenever the GPU runs out of memory.

        Pictures the model fails on are added to ``failed_pictures``. A stop request takes effect after the mini-batch
        running. Returns the mini-batch size that fit, or ``None`` once the job has ended with a reported failure.
        """
        if not self._load(job, failed_pictures):
            return None
        given_batch_size: int = batch_size
        start: int = 0
        single_until: int = 0
        is_reduction_unreported: bool = False
        while start < len(frame_keys) and not job.control.is_stop_requested:
            end: int = min(start + (1 if start < single_until else batch_size), len(frame_keys))
            part_count: int = end - start
            try:
                self._recognize_part(job, frame_keys[start:end], images[start:end], media_stamps[start:end])
            except WeightsAccessError as error:
                self._scheduler.dispatch(partial(self._on_access_needed, job, error))
                return None
            except Exception as error:
                is_out_of_memory: bool = isinstance(error, DeviceMemoryError)
                if part_count == 1:
                    LOGGER.exception("Recognizing %s failed.", frame_keys[start].label)
                    if not self._leave_out(job, frame_keys[start], error, failed_pictures):
                        return None
                    if is_out_of_memory:
                        # The picture does not fit at all, which tells nothing about how many of the others do.
                        batch_size = given_batch_size
                        self._fitting_batch_sizes[self._batch_key(job.model)] = batch_size
                        is_reduction_unreported = False
                    start = end
                elif is_out_of_memory:
                    LOGGER.warning("The GPU ran out of memory recognizing %s pictures at a time.", part_count)
                    batch_size //= 2
                    while batch_size >= part_count:
                        batch_size //= 2
                    self._fitting_batch_sizes[self._batch_key(job.model)] = batch_size
                    is_reduction_unreported = True
                else:
                    LOGGER.warning("Recognizing %s pictures together failed; trying them one by one.", part_count)
                    single_until = end
                continue
            self._is_model_proven = True
            self._failure_count = 0
            if is_reduction_unreported:
                self._scheduler.dispatch(partial(self._on_batch_reduced, job, batch_size))
                is_reduction_unreported = False
            start = end
        return batch_size

    def _load(self, job: InferenceJob, failed_pictures: list[FailedPicture]) -> bool:
        if self._session.is_loaded_for(job.model):
            return True
        self._dispatch_activity(f"Loading {job.model.weights_path} ...")
        try:
            self._session.load(job.model)
            return True
        except WeightsAccessError as error:
            self._scheduler.dispatch(partial(self._on_access_needed, job, error))
            return False
        except Exception as error:
            LOGGER.exception("Loading %s failed.", job.model.weights_path)
            self._fail(job, self._reason_of(error), failed_pictures)
        # Only after the except block, whose traceback keeps what was loaded so far on the GPU.
        self._session.unload()
        return False

    def _leave_out(
        self, job: InferenceJob, frame_key: FrameKey, error: Exception, failed_pictures: list[FailedPicture]
    ) -> bool:
        """Go on without a picture the model failed on; False once the model is taken as broken, which fails the job."""
        failed_picture: FailedPicture = FailedPicture(frame_key, self._reason_of(error))
        failed_pictures.append(failed_picture)
        job.control.advance(1)
        if not isinstance(error, DeviceMemoryError):
            self._failure_count += 1
        if self._failure_count >= (self.PROVEN_FAILURE_LIMIT if self._is_model_proven else self.FAILURE_LIMIT):
            self._failure_count = 0
            self._fail(job, failed_picture.text, failed_pictures)
            return False
        self._scheduler.dispatch(partial(self._on_progressed, job))
        return True

    def _fail(self, job: InferenceJob, message: str, failed_pictures: list[FailedPicture]) -> None:
        self._scheduler.dispatch(partial(self._on_failed, job, message, tuple(failed_pictures)))

    @staticmethod
    def _reason_of(error: Exception) -> str:
        return f"{type(error).__name__}: {error}"

    def _recognize_part(
        self,
        job: InferenceJob,
        frame_keys: list[FrameKey],
        images: list[Image.Image],
        media_stamps: list[MediaStamp],
    ) -> None:
        first_number: int = job.control.processed_count + 1
        last_number: int = job.control.processed_count + len(frame_keys)
        span: str = frame_keys[0].label if len(frame_keys) == 1 else f"{frame_keys[0].label} … {frame_keys[-1].label}"
        self._dispatch_activity(f"Inferring {span} ({first_number}-{last_number}/{len(job.frame_keys)}) ...")
        pictures: list[KeyedPicture] = [
            KeyedPicture(frame_key=frame_key, image=image) for frame_key, image in zip(frame_keys, images, strict=True)
        ]
        outcome: RecognitionOutcome = self._session.recognize(job.model, pictures, job.prompt)
        job.control.advance(len(frame_keys))
        self._scheduler.dispatch(partial(self._on_recognized, job, tuple(frame_keys), tuple(media_stamps), outcome))
        self._scheduler.dispatch(partial(self._on_progressed, job))
