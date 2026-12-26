import io
import os
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from threading import Lock
from typing import ClassVar

from PIL import Image

from ...data_types import ImageSize
from ...media import BrightnessScaling, LoadedImage, MediaItem, VideoFrameReader
from .image import ImagePreview
from .key import PreviewKey
from .latest import LatestPreviews
from .picture_info import PictureInfo


class PicturePreviewCache:
    """
    Images and video frames encoded as JPEG for the browser, which cannot display every format the models read.

    Pictures are downscaled when larger than the limit and the latest ones are kept in memory, so stepping back and
    forth through a video does not decode its frames again. Thumbnails are kept apart, so scrolling a gallery does not
    push out the pictures of the viewer. Findings stay in pixels of the full picture; the browser scales them with the
    picture size. Safe to use from several threads.
    """

    IMAGE_MAX_SIDE: ClassVar[int] = 4096
    FRAME_MAX_SIDE: ClassVar[int] = 1920
    THUMBNAIL_MIN_SIDE: ClassVar[int] = 64
    VIEWER_CAPACITY_BYTES: ClassVar[int] = 256 * 1024 * 1024
    THUMBNAIL_CAPACITY_BYTES: ClassVar[int] = 128 * 1024 * 1024
    JPEG_QUALITY: ClassVar[int] = 88
    LARGE_PIXEL_COUNT: ClassVar[int] = 50_000_000

    def __init__(self) -> None:
        self._lock: Lock = Lock()
        self._viewer_previews: LatestPreviews = LatestPreviews(self.VIEWER_CAPACITY_BYTES)
        self._thumbnails: LatestPreviews = LatestPreviews(self.THUMBNAIL_CAPACITY_BYTES)
        self._infos: dict[Path, PictureInfo] = {}
        self._large_picture_lock: Lock = Lock()

    @staticmethod
    def version_of(path: Path) -> str:
        """
        Version of a file.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        str
            Modification time in nanoseconds and size in bytes.

        Raises
        ------
        OSError
            If the file cannot be inspected.
        """
        status: os.stat_result = path.stat()
        return f"{status.st_mtime_ns}-{status.st_size}"

    def info_of(self, path: Path) -> PictureInfo:
        """
        Version and upright size of an image file, remembered until the file changes.

        The first call reads the header, but a PNG without an EXIF block before its pixels is decoded whole, so call
        it off the event loop.

        Parameters
        ----------
        path : Path
            Image file.

        Returns
        -------
        PictureInfo
            Info of the file.

        Raises
        ------
        ValueError
            If the image is too large.
        OSError
            If the file cannot be read as an image.
        """
        version: str = self.version_of(path)
        with self._lock:
            cached: PictureInfo | None = self._infos.get(path)
        if cached is not None and cached.version == version:
            return cached
        with LoadedImage.opened(path) as image, self._large_picture_turn(image.width * image.height):
            size: ImageSize = LoadedImage.upright_size_of(image)
            is_brightness_adjusted: bool = BrightnessScaling.is_needed_for(image)
        info: PictureInfo = PictureInfo(
            version=version, width=size.width, height=size.height, is_brightness_adjusted=is_brightness_adjusted
        )
        with self._lock:
            self._infos[path] = info
        return info

    def key_of(self, item: MediaItem, frame_index: int | None, max_side: int | None = None) -> PreviewKey:
        """
        Key of an encoded picture of the file as it is now.

        Parameters
        ----------
        item : MediaItem
            Open image or video.
        frame_index : int | None
            Zero-based frame of a video; ``None`` for an image.
        max_side : int | None, optional
            Longest side of the encoded picture, at most that of the viewer; the viewer size by default.

        Returns
        -------
        PreviewKey
            Key to ask for with ``preview``.

        Raises
        ------
        OSError
            If the file cannot be inspected.
        """
        largest_side: int = self._viewer_side_of(frame_index)
        return PreviewKey(
            path=item.path,
            version=self.version_of(item.path),
            frame_index=frame_index,
            max_side=largest_side if max_side is None else min(max_side, largest_side),
        )

    def preview(self, item: MediaItem, key: PreviewKey) -> ImagePreview:
        """
        Encode an upright image or video frame, unless it is kept.

        Parameters
        ----------
        item : MediaItem
            Open image or video.
        key : PreviewKey
            Picture of the item, from ``key_of``.

        Returns
        -------
        ImagePreview
            JPEG at most ``key.max_side`` pixels on its longer side.

        Raises
        ------
        OSError
            If the file cannot be read as an image.
        ValueError
            If the image is too large, the item is no video, or the frame cannot be decoded.
        """
        is_thumbnail: bool = key.max_side < self._viewer_side_of(key.frame_index)
        kept: LatestPreviews = self._thumbnails if is_thumbnail else self._viewer_previews
        cached: ImagePreview | None = kept.get(key)
        if cached is not None:
            return cached
        with self._decoding_turn(item, key):
            preview: ImagePreview = self.encode(self._pixels_of(item, key), key.max_side)
        kept.add(key, preview)
        return preview

    @classmethod
    def _viewer_side_of(cls, frame_index: int | None) -> int:
        return cls.IMAGE_MAX_SIDE if frame_index is None else cls.FRAME_MAX_SIDE

    def _decoding_turn(self, item: MediaItem, key: PreviewKey) -> AbstractContextManager[object]:
        if key.frame_index is not None:
            return nullcontext()
        info: PictureInfo = self.info_of(item.path)
        return self._large_picture_turn(info.width * info.height)

    def _large_picture_turn(self, pixel_count: int) -> AbstractContextManager[object]:
        # Several gigabytes would be taken if a gallery decoded its orthophotos all at the same time.
        return self._large_picture_lock if pixel_count > self.LARGE_PIXEL_COUNT else nullcontext()

    @staticmethod
    def _pixels_of(item: MediaItem, key: PreviewKey) -> Image.Image:
        if key.frame_index is None:
            return LoadedImage.open(item.path, key.max_side).image
        return VideoFrameReader(item.path, item.video_info).read_one(key.frame_index)

    @classmethod
    def encode(cls, image: Image.Image, max_side: int | None = None) -> ImagePreview:
        """
        Encode pixels as JPEG.

        Parameters
        ----------
        image : Image.Image
            RGB pixels.
        max_side : int | None, optional
            Longest side of the encoded image; ``IMAGE_MAX_SIDE`` by default.

        Returns
        -------
        ImagePreview
            JPEG of the image, downscaled when larger than ``max_side``.
        """
        limit: int = cls.IMAGE_MAX_SIDE if max_side is None else max_side
        encoded: Image.Image = image if image.mode == "RGB" else image.convert("RGB")
        if max(encoded.size) > limit:
            # Resized into a new image, so the full picture is neither copied nor changed.
            scale: float = limit / max(encoded.size)
            encoded = encoded.resize(
                (max(1, round(encoded.width * scale)), max(1, round(encoded.height * scale))),
                Image.Resampling.BICUBIC,
                reducing_gap=2.0,
            )
        buffer: io.BytesIO = io.BytesIO()
        encoded.save(buffer, format="JPEG", quality=cls.JPEG_QUALITY)
        return ImagePreview(content=buffer.getvalue(), media_type="image/jpeg")
