import threading
from collections.abc import Callable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import ClassVar

from ...media import MediaItem, PlaybackProxyWriter
from ...storage import PlaybackStore
from ..messages.status_notifier import StatusNotifier
from ..scheduling.task_scheduler import TaskScheduler
from ..working_state import WorkingState
from .state import PlaybackState


class PlaybackPreparer:
    """
    Encodes browser-playable copies of open videos the browser cannot decode, off the owning thread.

    It also tells which file to play.

    A copy is made once per video and cached in the data directory. Why an encoding failed is kept, and the encoding
    can be retried.
    Copies are encoded one at a time on a thread of their own, so a long encoding never holds up the threads serving
    previews and saves. Once the copies take more than ``COPY_BYTE_LIMIT``, the least recently played ones are
    deleted on that thread, but never those of the videos any task has open. Encoding a video no task has open any more
    is given up, so it does not hold up the others.
    """

    COPY_BYTE_LIMIT: ClassVar[int] = 10 * 1000**3

    def __init__(
        self,
        scheduler: TaskScheduler,
        store: PlaybackStore,
        working: WorkingState,
        notifier: StatusNotifier,
        kept_sources: Callable[[], Iterable[Path]],
    ) -> None:
        """
        Start with no video to encode.

        Parameters
        ----------
        scheduler : TaskScheduler
            Thread owning the workspace, running the encoding elsewhere.
        store : PlaybackStore
            Folder caching the playable copies.
        working : WorkingState
            Open media.
        notifier : StatusNotifier
            Views told about the progress.
        kept_sources : Callable[[], Iterable[Path]]
            Files whose copies are never deleted to make room: those any task has open.
        """
        self._scheduler: TaskScheduler = scheduler
        self._store: PlaybackStore = store
        self._working: WorkingState = working
        self._notifier: StatusNotifier = notifier
        self._kept_sources: Callable[[], Iterable[Path]] = kept_sources
        self._writer: PlaybackProxyWriter = PlaybackProxyWriter()
        self._encoder: ThreadPoolExecutor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="playback-copy")
        # Replaced as a whole on the owning thread, so the encoding thread reads the latest one.
        self._open_paths: frozenset[Path] = frozenset()
        self._encodings: dict[Path, threading.Event] = {}
        self._failure_reasons: dict[Path, str] = {}

    def state_of(self, path: Path) -> PlaybackState:
        """
        Whether an open video has a browser-playable copy.

        Parameters
        ----------
        path : Path
            Open video.

        Returns
        -------
        PlaybackState
            State of its copy; ``NONE`` for an image.
        """
        if path in self._encodings:
            return PlaybackState.PREPARING
        if path in self._failure_reasons:
            return PlaybackState.FAILED
        if self._store.existing(path) is not None:
            return PlaybackState.READY
        return PlaybackState.NONE

    def failure_of(self, path: Path) -> str | None:
        """
        Why the last attempt to encode a copy of an open video failed.

        Parameters
        ----------
        path : Path
            Open video.

        Returns
        -------
        str | None
            Reason written for people; ``None`` unless the state of the video is ``FAILED``.
        """
        return self._failure_reasons.get(path)

    def path_of(self, path: Path) -> Path:
        """
        File the browser plays for an open video: its playable copy when one exists, else the file itself.

        Parameters
        ----------
        path : Path
            Open video.

        Returns
        -------
        Path
            File to serve.

        Raises
        ------
        KeyError
            If the file is not open.
        ValueError
            If the file is not a video.
        """
        item: MediaItem = self._working.media_item(path)
        item.require_video()
        copy: Path | None = self._store.existing(item.path)
        if copy is None:
            return item.path
        self._store.mark_played(copy)
        return copy

    def prepare(self, path: Path) -> None:
        """
        Encode a browser-playable copy of an open video off the owning thread, unless one exists or is being made.

        Parameters
        ----------
        path : Path
            Open video the browser cannot decode.

        Raises
        ------
        KeyError
            If the file is not open.
        ValueError
            If the file is not a video.
        """
        item: MediaItem = self._working.media_item(path)
        item.require_video()
        match self.state_of(path):
            case PlaybackState.PREPARING | PlaybackState.READY:
                return
            case PlaybackState.NONE | PlaybackState.FAILED:
                pass
        _ = self._failure_reasons.pop(path, None)
        self._open_paths = frozenset(self._kept_sources())
        cancelled: threading.Event = threading.Event()
        self._encodings[path] = cancelled
        self._notifier.inform(f"The browser cannot play {path.name}; preparing a playable copy ...")
        encoding: Future[Path] = self._encoder.submit(
            self._writer.write, item, self._store.path_of(item.path), cancelled
        )
        encoding.add_done_callback(
            lambda finished: self._scheduler.dispatch(lambda: self._on_finished(path, cancelled, finished))
        )

    def follow_open_files(self) -> None:
        """Give up encoding the videos no task has open any more, e.g. after files were closed."""
        self._open_paths = frozenset(self._kept_sources())
        for path in self._encodings.keys() - self._open_paths:
            self._encodings.pop(path).set()

    def clean_up(self) -> None:
        """Delete partial copies left behind by a crash and copies beyond the limit, off the owning thread."""
        removing: Future[int] = self._encoder.submit(self._store.remove_abandoned_partials)
        removing.add_done_callback(lambda finished: self._scheduler.dispatch(lambda: self._on_trimmed(finished)))
        self.keep_within_limit()

    def keep_within_limit(self) -> None:
        """Delete the least recently played copies off the owning thread while they take more than the limit."""
        self._open_paths = frozenset(self._kept_sources())
        # Looked up when its turn comes, as files may be opened while an encoding holds it up.
        trimming: Future[int] = self._encoder.submit(
            lambda: self._store.keep_within(self.COPY_BYTE_LIMIT, self._open_paths)
        )
        trimming.add_done_callback(lambda finished: self._scheduler.dispatch(lambda: self._on_trimmed(finished)))

    def stop(self) -> None:
        """Abort the encoding in progress and drop the queued ones, without waiting, e.g. when the server quits."""
        self._writer.stop()
        self._encoder.shutdown(wait=False, cancel_futures=True)

    def _on_finished(self, path: Path, cancelled: threading.Event, finished: Future[Path]) -> None:
        if self._encodings.get(path) is not cancelled:
            # Given up; the video may have been opened and encoded again since.
            return
        del self._encodings[path]
        if finished.cancelled():
            return
        error: BaseException | None = finished.exception()
        match error:
            case None:
                self._on_prepared(path)
            case Exception():
                self._on_failed(path, error)
            case _:
                raise error

    def _on_prepared(self, path: Path) -> None:
        self._notifier.inform(f"Prepared a playable copy of {path.name}.")
        self.keep_within_limit()

    def _on_trimmed(self, finished: Future[int]) -> None:
        if finished.cancelled():
            return
        error: BaseException | None = finished.exception()
        match error:
            case None:
                pass
            case Exception():
                self._notifier.alert("Could not delete old playable copies of videos", str(error))
            case _:
                raise error

    def _on_failed(self, path: Path, error: Exception) -> None:
        reason: str | None = error.strerror if isinstance(error, OSError) else None
        self._failure_reasons[path] = reason or str(error) or type(error).__name__
        self._notifier.inform(f"Could not prepare a playable copy of {path.name}.")
