from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import numpy as np
from video_handler import VideoBackend, VideoMetadata, VideoReaderFactory

from ...data_types import Float64Array, ImageSize
from .mp4_frame_times import Mp4FrameTimes


@dataclass(frozen=True)
class VideoInfo:
    """
    Stream properties of a video file.

    Attributes
    ----------
    frame_count : int
        Number of frames.
    fps : float
        Average frame rate.
    size : ImageSize
        Frame size in pixels.
    frame_seconds : tuple[float, ...] | None, optional
        Time of every frame from the first one, when a constant frame rate does not give it; ``None`` when it does.

    Raises
    ------
    ValueError
        If the video has no frame, no positive frame rate, or times of another number of frames.
    """

    FALLBACK_FPS: ClassVar[float] = 30.0
    # Half a frame off, going to a frame by its index arrives at another one.
    MAXIMUM_DRIFT_FRAMES: ClassVar[float] = 0.25

    frame_count: int
    fps: float
    size: ImageSize
    frame_seconds: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        if self.frame_count <= 0:
            raise ValueError(f"a video needs at least one frame. got {self.frame_count}")
        if self.fps <= 0:
            raise ValueError(f"fps must be positive. got {self.fps}")
        if self.frame_seconds is not None and len(self.frame_seconds) != self.frame_count:
            raise ValueError(f"{self.frame_count} frames need as many times. got {len(self.frame_seconds)}")

    @classmethod
    def probe(cls, path: Path) -> "VideoInfo":
        """
        Read the stream properties of a video file without decoding its frames.

        The frames of MP4 and QuickTime files are counted and timed by their sample table, other files are taken to
        have the constant frame rate they state.

        Parameters
        ----------
        path : Path
            Video file.

        Returns
        -------
        VideoInfo
            Frame count, frame rate and size.

        Raises
        ------
        FileNotFoundError
            If the file does not exist.
        ValueError
            If the file cannot be opened as a video or reports no frame.
        """
        with VideoReaderFactory(backend=VideoBackend.OPENCV).build(str(path)) as reader:
            metadata: VideoMetadata = reader.metadata
        size: ImageSize = ImageSize(width=metadata.width, height=metadata.height)
        fps: float = metadata.fps if metadata.fps > 0 else cls.FALLBACK_FPS
        times: Float64Array | None = Mp4FrameTimes.read(path)
        if times is None:
            return cls(frame_count=metadata.frame_count, fps=fps, size=size)
        frame_count: int = int(times.size)
        if frame_count < 2 or np.abs(times * fps - np.arange(frame_count)).max() <= cls.MAXIMUM_DRIFT_FRAMES:
            return cls(frame_count=frame_count, fps=fps, size=size)
        average_fps: float = (frame_count - 1) / float(times[-1]) if times[-1] > 0 else fps
        return cls(frame_count=frame_count, fps=average_fps, size=size, frame_seconds=tuple(times.tolist()))

    def seconds_of(self, frame_index: int) -> float:
        """
        Time of a frame from the start of the video.

        Parameters
        ----------
        frame_index : int
            Zero-based frame index.

        Returns
        -------
        float
            Seconds.
        """
        return frame_index / self.fps if self.frame_seconds is None else self.frame_seconds[frame_index]

    def timestamp_of(self, frame_index: int) -> str:
        """
        Time of a frame written for people.

        Parameters
        ----------
        frame_index : int
            Zero-based frame index.

        Returns
        -------
        str
            ``m:ss.mmm``, or ``h:mm:ss.mmm`` from an hour on.
        """
        total_milliseconds: int = round(self.seconds_of(frame_index) * 1000)
        hours, remainder = divmod(total_milliseconds, 3_600_000)
        minutes, remainder = divmod(remainder, 60_000)
        seconds, milliseconds = divmod(remainder, 1000)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}.{milliseconds:03d}"
        return f"{minutes}:{seconds:02d}.{milliseconds:03d}"
