from collections import deque
from collections.abc import Generator, Iterator
from threading import Condition, Thread
from types import TracebackType
from typing import ClassVar, Self

from PIL import Image

from .picture import LoadedPicture


class PicturePrefetcher:
    """
    Reads pictures on a thread of its own ahead of their use, handing them over in their order.

    While the pictures already read are being used, e.g. recognized on the GPU, the next ones are decoded, so their
    user does not wait for the decoding. At most ``held_count`` pictures, and no more than ``MAXIMUM_HELD_BYTES`` of
    pixels unless a single picture is larger, wait to be taken. The pictures are pulled from one generator on the
    reading thread only, so a video is still streamed once in order, and the generator is closed on that thread.

    Iterate it once and call ``close`` when done, or use it in a ``with`` block. An error raised by the generator is
    raised to the user once the pictures read before it are taken.
    """

    MAXIMUM_HELD_BYTES: ClassVar[int] = 512 * 1024 * 1024

    def __init__(self, pictures: Generator[LoadedPicture], held_count: int) -> None:
        """
        Start reading.

        Parameters
        ----------
        pictures : Generator[LoadedPicture]
            Pictures to read, used from the reading thread only from now on.
        held_count : int
            Most pictures waiting to be taken.

        Raises
        ------
        ValueError
            If ``held_count`` is below 1.
        """
        if held_count < 1:
            raise ValueError(f"held_count must be at least 1. got {held_count}")
        self._pictures: Generator[LoadedPicture] = pictures
        self._held_count: int = held_count
        self._held: deque[LoadedPicture] = deque()
        self._held_bytes: int = 0
        self._condition: Condition = Condition()
        self._is_closed: bool = False
        self._is_exhausted: bool = False
        self._error: Exception | None = None
        self._thread: Thread = Thread(target=self._read, name="picture-prefetcher", daemon=True)
        self._thread.start()

    def __iter__(self) -> Iterator[LoadedPicture]:
        """
        Iterate the pictures.

        Returns
        -------
        Iterator[LoadedPicture]
            This prefetcher.
        """
        return self

    def __next__(self) -> LoadedPicture:
        """
        Take the next picture, waiting until it is read.

        Returns
        -------
        LoadedPicture
            Next picture in the generator's order.

        Raises
        ------
        StopIteration
            Once every picture was taken, or after ``close``.
        Exception
            The error the generator raised, once the pictures read before it were taken.
        """
        with self._condition:
            while not self._held and not self._is_exhausted and not self._is_closed:
                _ = self._condition.wait()
            if self._held:
                picture: LoadedPicture = self._held.popleft()
                self._held_bytes -= self._bytes_of(picture)
                self._condition.notify_all()
                return picture
            error: Exception | None = self._error
            self._error = None
        if error is not None:
            raise error
        raise StopIteration

    def __enter__(self) -> Self:
        """
        Use the prefetcher in a ``with`` block, which closes it.

        Returns
        -------
        Self
            This prefetcher.
        """
        return self

    def __exit__(
        self, error_type: type[BaseException] | None, error: BaseException | None, traceback: TracebackType | None
    ) -> None:
        """
        Close the prefetcher.

        Parameters
        ----------
        error_type : type[BaseException] | None
            Type of the error leaving the block.
        error : BaseException | None
            Error leaving the block.
        traceback : TracebackType | None
            Where it was raised.
        """
        self.close()

    def hold_at_most(self, held_count: int) -> None:
        """
        Change how many pictures may wait to be taken, e.g. when they are used in smaller groups.

        Pictures already waiting beyond the new count stay; reading resumes once fewer wait.

        Parameters
        ----------
        held_count : int
            Most pictures waiting to be taken from now on.

        Raises
        ------
        ValueError
            If ``held_count`` is below 1.
        """
        if held_count < 1:
            raise ValueError(f"held_count must be at least 1. got {held_count}")
        with self._condition:
            self._held_count = held_count
            self._condition.notify_all()

    def close(self) -> None:
        """
        Stop reading, drop the pictures not taken, and wait until the reading thread has ended.

        The thread ends once the picture it is decoding, if any, is read; the ones after it are not read.
        """
        with self._condition:
            self._is_closed = True
            self._held.clear()
            self._held_bytes = 0
            self._condition.notify_all()
        self._thread.join()

    @staticmethod
    def _bytes_of(picture: LoadedPicture) -> int:
        image: Image.Image | Exception = picture.image_or_error
        if isinstance(image, Exception):
            return 0
        return image.width * image.height * len(image.getbands())

    def _is_full(self) -> bool:
        return len(self._held) >= self._held_count or (bool(self._held) and self._held_bytes >= self.MAXIMUM_HELD_BYTES)

    def _read(self) -> None:
        try:
            self._pull()
        except Exception as error:  # noqa: BLE001 - handed to the user of the pictures, who reports it
            with self._condition:
                self._error = error
        finally:
            with self._condition:
                self._is_exhausted = True
                self._condition.notify_all()

    def _pull(self) -> None:
        try:
            while True:
                with self._condition:
                    while self._is_full() and not self._is_closed:
                        _ = self._condition.wait()
                    if self._is_closed:
                        return
                picture: LoadedPicture | None = next(self._pictures, None)
                if picture is None:
                    return
                with self._condition:
                    if self._is_closed:
                        return
                    self._held.append(picture)
                    self._held_bytes += self._bytes_of(picture)
                    self._condition.notify_all()
        finally:
            self._pictures.close()
