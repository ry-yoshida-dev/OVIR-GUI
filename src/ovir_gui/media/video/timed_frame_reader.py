from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import ClassVar

import cv2
import numpy as np

from ...data_types import Float64Array, Int64Array


class TimedFrameReader:
    """
    Reads frames of a video whose frames are not evenly spaced in time, finding each one by its time.

    OpenCV goes to a frame by its index at the average frame rate, which is another frame where the rate differs. Here
    it is sent to a moment before the wanted frame, the time of the frame it arrives at tells which one that is, and
    the frames up to the wanted one are passed over one by one.
    """

    SEEK_DISTANCE: ClassVar[int] = 48
    FIRST_LEAD: ClassVar[int] = 2
    TIME_TOLERANCE_SECONDS: ClassVar[float] = 1e-4

    def __init__(self, path: Path, frame_seconds: Sequence[float]) -> None:
        """
        Read from a file opened for every call.

        Parameters
        ----------
        path : Path
            Video file.
        frame_seconds : Sequence[float]
            Time of every frame from the first one, ascending.
        """
        self._path: Path = path
        self._frame_seconds: Float64Array = np.asarray(frame_seconds, dtype=np.float64)

    def read(self, frame_indices: Sequence[int]) -> Iterator[tuple[int, object]]:
        """
        Decode some frames.

        Parameters
        ----------
        frame_indices : Sequence[int]
            Frames to read, ascending.

        Yields
        ------
        tuple[int, object]
            Frame index and BGR pixels, ending early where the video cannot be decoded.

        Raises
        ------
        ValueError
            If the video cannot be opened.
        """
        capture: cv2.VideoCapture = cv2.VideoCapture(str(self._path))
        try:
            if not capture.isOpened() or not capture.grab():
                raise ValueError(f"{self._path.name} cannot be read as a video.")
            start_seconds: float = self._seconds_of(capture)
            position: int = 0
            for frame_index in frame_indices:
                if frame_index - position > self.SEEK_DISTANCE:
                    position = self._go_before(capture, frame_index, position, start_seconds)
                while position < frame_index:
                    if not capture.grab():
                        return
                    position += 1
                is_read, pixels = capture.retrieve()
                if not is_read:
                    return
                yield frame_index, pixels
        finally:
            capture.release()

    def _go_before(self, capture: cv2.VideoCapture, frame_index: int, position: int, start_seconds: float) -> int:
        """Grab a frame at or shortly before a wanted one and return its index; the first frame if none is found."""
        frame_rate: float = capture.get(cv2.CAP_PROP_FPS)
        lead: int = self.FIRST_LEAD
        while frame_index - lead > position:
            target_seconds: float = start_seconds + float(self._frame_seconds[frame_index - lead])
            _ = capture.set(cv2.CAP_PROP_POS_FRAMES, int(target_seconds * frame_rate))
            if capture.grab():
                arrived: int | None = self._index_at(self._seconds_of(capture) - start_seconds)
                if arrived is not None and arrived <= frame_index:
                    return arrived
            lead *= 4
        # Nothing before the frame was reached, so every frame is passed over from the start.
        _ = capture.open(str(self._path))
        _ = capture.grab()
        return 0

    def _index_at(self, seconds: float) -> int | None:
        """Frame shown at a time; ``None`` if that is no frame's time or that of several."""
        matching: Int64Array = np.flatnonzero(np.abs(self._frame_seconds - seconds) < self.TIME_TOLERANCE_SECONDS)
        return int(matching[0]) if matching.size == 1 else None

    @staticmethod
    def _seconds_of(capture: cv2.VideoCapture) -> float:
        return float(capture.get(cv2.CAP_PROP_POS_MSEC)) / 1000
