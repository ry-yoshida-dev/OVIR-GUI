import bisect
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import ClassVar

import cv2
import numpy as np
from PIL import Image
from video_handler import OpenCVVideoWriter, OpenCVWriteOptions, VideoCodec, VideoWriteParameters

from ...data_types import UInt8Array
from ...media import MediaItem, VideoFrameReader, VideoInfo
from ..overlay_renderer import OverlayRenderer
from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem
from ..progress import ExportProgress


class AnnotatedVideoWriter:
    """
    Saves every exported video with its findings drawn on every frame, as ``annotated/<stem>_annotated.mp4``.

    Each frame shows the result of the latest exported frame at or before it, so a video sampled every few frames
    plays smoothly at its own frame rate. The files written have a constant frame rate, so the frames of a video whose
    frame rate varies are repeated, or left out where they follow faster than ``MAXIMUM_FPS``, to be shown at their
    times. Long still parts would be repeated hundreds of thousands of times, so the frame rate is lowered to write at
    most ``MAXIMUM_REPETITION`` times the frames of the video, or ``UNLIMITED_FRAME_COUNT`` where that is more.
    """

    DIRECTORY_NAME: ClassVar[str] = "annotated"
    MAXIMUM_FPS: ClassVar[float] = 60.0
    MAXIMUM_REPETITION: ClassVar[int] = 10
    UNLIMITED_FRAME_COUNT: ClassVar[int] = 36_000

    def __init__(self, renderer: OverlayRenderer, progress: ExportProgress | None = None) -> None:
        """
        Save videos drawn by a renderer.

        Parameters
        ----------
        renderer : OverlayRenderer
            Drawing of the findings.
        progress : ExportProgress | None
            Progress of the export, advanced by every frame and stopping it once cancelled; ``None`` follows nothing.
        """
        self._renderer: OverlayRenderer = renderer
        self._progress: ExportProgress = progress or ExportProgress()

    def write(
        self,
        items: Sequence[ExportItem],
        media: Mapping[Path, MediaItem],
        pictures: PictureFiles,
        directory: Path,
    ) -> tuple[Path, ...]:
        """
        Draw and encode the videos.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures; frames of videos are grouped per video.
        media : Mapping[Path, MediaItem]
            Open media with their stream properties.
        pictures : PictureFiles
            Names of the pictures, told about the videos that are missing.
        directory : Path
            Output directory.

        Returns
        -------
        tuple[Path, ...]
            Written videos.

        Raises
        ------
        OSError
            If a video cannot be written.
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        by_video: dict[Path, dict[int, ExportItem]] = {}
        for item in items:
            if item.frame_key.frame_index is not None:
                by_video.setdefault(item.frame_key.path, {})[item.frame_key.frame_index] = item
        target_directory: Path = directory / self.DIRECTORY_NAME
        written: list[Path] = []
        drawn: dict[Path, MediaItem] = {
            path: video for path in by_video if (video := media.get(path)) is not None and video.video is not None
        }
        self._progress.begin("Drawing frame", sum(item.video_info.frame_count for item in drawn.values()))
        for path, frame_items in by_video.items():
            media_item: MediaItem | None = drawn.get(path)
            if media_item is None:
                continue
            if not path.is_file():
                for item in frame_items.values():
                    pictures.skip(item.frame_key)
                continue
            target: Path = pictures.targets.claim(target_directory / f"{pictures.names.stem_of(path)}_annotated.mp4")
            with pictures.targets.writing(target) as partial:
                self._write_video(media_item, frame_items, partial)
            written.append(target)
        return tuple(written)

    @classmethod
    def _written_fps(cls, video: VideoInfo) -> float:
        """Rate at which most frames of the video follow each other, lower for a video with long still parts."""
        if video.frame_seconds is None:
            return video.fps
        interval: float = float(np.median(np.diff(video.frame_seconds)))
        fps: float = max(video.fps, min(1.0 / interval, cls.MAXIMUM_FPS) if interval > 0.0 else cls.MAXIMUM_FPS)
        last_seconds: float = video.seconds_of(video.frame_count - 1)
        largest_count: int = max(video.frame_count * cls.MAXIMUM_REPETITION, cls.UNLIMITED_FRAME_COUNT)
        return min(fps, largest_count / last_seconds) if last_seconds > 0.0 else fps

    def _write_until(
        self,
        writer: OpenCVVideoWriter,
        end_count: int,
        annotated: Callable[[int, Image.Image], UInt8Array],
        shown: tuple[int, Image.Image],
    ) -> None:
        """Write one frame as often as needed for the file to hold ``end_count`` frames; not at all when it does."""
        if writer.written_frame_count >= end_count:
            return
        pixels: UInt8Array = annotated(*shown)
        while writer.written_frame_count < end_count:
            self._progress.check()
            writer.write(pixels)

    def _write_video(self, media_item: MediaItem, frame_items: dict[int, ExportItem], target: Path) -> None:
        frame_indices: list[int] = sorted(frame_items)
        video: VideoInfo = media_item.video_info
        reader: VideoFrameReader = VideoFrameReader(media_item.path, video)
        fps: float = self._written_fps(video)

        def annotated(frame_index: int, picture: Image.Image) -> UInt8Array:
            position: int = bisect.bisect_right(frame_indices, frame_index)
            if position:
                item: ExportItem = frame_items[frame_indices[position - 1]]
                picture = self._renderer.render(picture, item.result, item.labels)
            return np.ascontiguousarray(np.asarray(picture, dtype=np.uint8)[:, :, ::-1])

        with OpenCVVideoWriter(
            str(target),
            VideoWriteParameters(fps=fps),
            OpenCVWriteOptions(codec=VideoCodec.MP4V),
        ) as writer:
            # A frame is written once the next one tells how long it is shown.
            shown: tuple[int, Image.Image] | None = None
            for frame_index, picture in reader.read(range(video.frame_count)):
                if shown is not None:
                    first_slot: int = (
                        frame_index if video.frame_seconds is None else round(video.seconds_of(frame_index) * fps)
                    )
                    self._write_until(writer, first_slot, annotated, shown)
                shown = (frame_index, picture)
                self._progress.advance()
            if shown is not None:
                self._write_until(writer, writer.written_frame_count + 1, annotated, shown)
        # OpenCV reports no failed write, such as one on a full disk; the finished file then lacks its frames.
        capture: cv2.VideoCapture = cv2.VideoCapture(str(target))
        try:
            readable_count: int = int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) if capture.isOpened() else 0
        finally:
            capture.release()
        if readable_count < max(1, writer.written_frame_count):
            raise OSError(
                f"The annotated video of {media_item.path.name} could not be written completely; the disk may be full."
            )
