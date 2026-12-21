from collections import OrderedDict
from threading import Lock

from .image import ImagePreview
from .key import PreviewKey


class LatestPreviews:
    """Encoded pictures used last, kept in memory up to a number of bytes. Safe to use from several threads."""

    def __init__(self, capacity_bytes: int) -> None:
        """
        Start without any picture.

        Parameters
        ----------
        capacity_bytes : int
            Most bytes kept; the pictures unused for longest are dropped first.
        """
        self._capacity_bytes: int = capacity_bytes
        self._lock: Lock = Lock()
        self._previews: OrderedDict[PreviewKey, ImagePreview] = OrderedDict()
        self._kept_bytes: int = 0

    def get(self, key: PreviewKey) -> ImagePreview | None:
        """
        Kept picture, now the one used last.

        Parameters
        ----------
        key : PreviewKey
            Picture to look up.

        Returns
        -------
        ImagePreview | None
            ``None`` when it is not kept.
        """
        with self._lock:
            preview: ImagePreview | None = self._previews.get(key)
            if preview is not None:
                self._previews.move_to_end(key)
            return preview

    def add(self, key: PreviewKey, preview: ImagePreview) -> None:
        """
        Keep a picture as the one used last.

        Parameters
        ----------
        key : PreviewKey
            Picture.
        preview : ImagePreview
            Its encoded pixels.
        """
        with self._lock:
            replaced: ImagePreview | None = self._previews.pop(key, None)
            self._kept_bytes += len(preview.content) - (0 if replaced is None else len(replaced.content))
            self._previews[key] = preview
            while self._kept_bytes > self._capacity_bytes:
                dropped: tuple[PreviewKey, ImagePreview] = self._previews.popitem(last=False)
                self._kept_bytes -= len(dropped[1].content)
