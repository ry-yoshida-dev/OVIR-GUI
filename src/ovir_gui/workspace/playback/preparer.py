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

    A copy is made once per video and cached in the data directory; a failed encoding is reported and can be retried.
    Copies are encoded one at a time on a thread of their own, so a long encoding never holds up the threads serving
    previews and saves. Once the copies take more than ``COPY_BYTE_LIMIT``, the least recently played ones are
    deleted on that thread, but never those of the videos any task has open.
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
        self._preparing_paths: set[Path] = set()
        self._failed_paths: set[Path] = set()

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
        if path in self._preparing_paths:
            return PlaybackState.PREPARING
        if path in self._failed_paths:
            return PlaybackState.FAILED
        if self._store.existing(path) is not None:
            return PlaybackState.READY
        return PlaybackState.NONE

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
        self._failed_paths.discard(path)
        self._preparing_paths.add(path)
        self._notifier.inform(f"The browser cannot play {path.name}; preparing a playable copy ...")
        encoding: Future[Path] = self._encoder.submit(self._writer.write, item, self._store.path_of(item.path))
        encoding.add_done_callback(lambda finished: self._scheduler.dispatch(lambda: self._on_finished(path, finished)))

    def keep_within_limit(self) -> None:
        """Delete the least recently played copies off the owning thread while they take more than the limit."""
        kept_sources: tuple[Path, ...] = tuple(self._kept_sources())
        trimming: Future[int] = self._encoder.submit(self._store.keep_within, self.COPY_BYTE_LIMIT, kept_sources)
        trimming.add_done_callback(lambda finished: self._scheduler.dispatch(lambda: self._on_trimmed(finished)))

    def stop(self) -> None:
        """Abort the encoding in progress and drop the queued ones, without waiting, e.g. when the server quits."""
        self._writer.stop()
        self._encoder.shutdown(wait=False, cancel_futures=True)

    def _on_finished(self, path: Path, finished: Future[Path]) -> None:
        if finished.cancelled():
            self._preparing_paths.discard(path)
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
        self._preparing_paths.discard(path)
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
        self._preparing_paths.discard(path)
        self._failed_paths.add(path)
        self._notifier.alert(f"Could not prepare a playable copy of {path.name}", str(error))
