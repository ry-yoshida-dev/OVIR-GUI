import bisect
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import ClassVar

import cv2
import numpy as np
from PIL import Image
from video_handler import OpenCVVideoWriter, OpenCVWriteOptions, VideoCodec, VideoWriteParameters

from ...media import MediaItem, VideoFrameReader
from ..overlay_renderer import OverlayRenderer
from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem
from ..progress import ExportProgress


class AnnotatedVideoWriter:
    """
    Saves every exported video with its findings drawn on every frame, as ``annotated/<stem>_annotated.mp4``.

    Each frame shows the result of the latest exported frame at or before it, so a video sampled every few frames
    plays smoothly at its own frame rate.
    """

    DIRECTORY_NAME: ClassVar[str] = "annotated"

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

    def _write_video(self, media_item: MediaItem, frame_items: dict[int, ExportItem], target: Path) -> None:
        frame_indices: list[int] = sorted(frame_items)
        reader: VideoFrameReader = VideoFrameReader(media_item.path, media_item.video_info)
        with OpenCVVideoWriter(
            str(target),
            VideoWriteParameters(fps=media_item.video_info.fps),
            OpenCVWriteOptions(codec=VideoCodec.MP4V),
        ) as writer:
            for frame_index, picture in reader.read(range(media_item.video_info.frame_count)):
                position: int = bisect.bisect_right(frame_indices, frame_index)
                annotated: Image.Image = picture
                if position:
                    item: ExportItem = frame_items[frame_indices[position - 1]]
                    annotated = self._renderer.render(picture, item.result, item.labels)
                writer.write(np.ascontiguousarray(np.asarray(annotated, dtype=np.uint8)[:, :, ::-1]))
                self._progress.advance()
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
