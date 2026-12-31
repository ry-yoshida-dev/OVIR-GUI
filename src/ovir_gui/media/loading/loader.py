from collections.abc import Generator, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from ..frame_key import FrameKey
from ..item import MediaItem
from ..stamp import MediaStamp
from ..video.frame_reader import VideoFrameReader
from .image import LoadedImage
from .picture import LoadedPicture


@dataclass(frozen=True)
class PictureLoader:
    """
    Reads the pixels of images and video frames, streaming each video once for all of its requested frames.

    Attributes
    ----------
    media : dict[Path, MediaItem]
        Open media by path, telling videos apart and giving their stream properties.
    """

    media: dict[Path, MediaItem]

    def load(self, frame_keys: Sequence[FrameKey]) -> Generator[LoadedPicture]:
        """
        Read pictures in the given order, streaming each ascending run of frames of one video in one pass.

        Parameters
        ----------
        frame_keys : Sequence[FrameKey]
            Images and video frames to read.

        Yields
        ------
        LoadedPicture
            Each key with its RGB pixels, or the error that kept it from being read. A frame missing from its video
            is reported as ``ValueError``.
        """
        position: int = 0
        while position < len(frame_keys):
            frame_key: FrameKey = frame_keys[position]
            item: MediaItem | None = self.media.get(frame_key.path)
            if frame_key.frame_index is None or item is None or item.video is None:
                media_stamp: MediaStamp | None = self._stamp_of(frame_key.path)
                yield LoadedPicture(frame_key, self._load_image(frame_key), media_stamp)
                position += 1
                continue
            end: int = position + 1
            while end < len(frame_keys) and self._is_continuing_run(frame_keys[end - 1], frame_keys[end]):
                end += 1
            yield from self._load_frames(item, frame_keys[position:end])
            position = end

    @staticmethod
    def _is_continuing_run(previous: FrameKey, following: FrameKey) -> bool:
        return (
            following.path == previous.path
            and previous.frame_index is not None
            and following.frame_index is not None
            and following.frame_index > previous.frame_index
        )

    @staticmethod
    def _load_image(frame_key: FrameKey) -> Image.Image | Exception:
        try:
            return LoadedImage.open(frame_key.path).image
        except Exception as error:  # noqa: BLE001
            return error

    @staticmethod
    def _stamp_of(path: Path) -> MediaStamp | None:
        try:
            return MediaStamp.from_path(path)
        except OSError:
            return None

    @classmethod
    def _load_frames(cls, item: MediaItem, frame_keys: Sequence[FrameKey]) -> Iterator[LoadedPicture]:
        media_stamp: MediaStamp | None = cls._stamp_of(item.path)
        keys_by_index: dict[int, FrameKey] = {key.frame_index: key for key in frame_keys if key.frame_index is not None}
        try:
            for frame_index, image in VideoFrameReader(item.path, item.video_info).read(list(keys_by_index)):
                frame_key: FrameKey | None = keys_by_index.pop(frame_index, None)
                if frame_key is not None:
                    yield LoadedPicture(frame_key, image, media_stamp)
        except Exception as error:  # noqa: BLE001
            for frame_key in keys_by_index.values():
                yield LoadedPicture(frame_key, error, media_stamp)
            return
        for frame_key in keys_by_index.values():
            yield LoadedPicture(frame_key, ValueError(f"{frame_key.label} could not be decoded."), media_stamp)
