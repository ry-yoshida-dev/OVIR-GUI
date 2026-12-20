import threading
import time
from collections.abc import Generator
from pathlib import Path

import pytest
from PIL import Image

from ovir_gui.media import FrameKey, LoadedPicture, MediaStamp, PictureReadAhead

STAMP: MediaStamp = MediaStamp(mtime_ns=1, size=1)


class CountedPictures:
    """Generator of small pictures counting how many were read and telling whether it was closed."""

    def __init__(self, count: int | None, failing_after: int | None = None, side: int = 4) -> None:
        self.count: int | None = count
        self.failing_after: int | None = failing_after
        self.side: int = side
        self.read_count: int = 0
        self.is_closed: bool = False
        self.reading_thread_names: set[str] = set()

    def generate(self) -> Generator[LoadedPicture]:
        index: int = 0
        try:
            while self.count is None or index < self.count:
                if self.failing_after is not None and index == self.failing_after:
                    raise OSError("the disk went away")
                self.reading_thread_names.add(threading.current_thread().name)
                self.read_count += 1
                image: Image.Image = Image.new("RGB", (self.side, self.side))
                yield LoadedPicture(FrameKey(Path(f"{index}.png"), None), image, STAMP)
                index += 1
        finally:
            self.is_closed = True


def wait_until_read(pictures: CountedPictures, count: int) -> None:
    deadline: float = time.monotonic() + 10.0
    while pictures.read_count < count:
        assert time.monotonic() < deadline, "the pictures were not read"
        time.sleep(0.001)
    time.sleep(0.05)


def is_reading_thread_alive() -> bool:
    return any(thread.name == "picture-read-ahead" for thread in threading.enumerate())


class TestPictureReadAhead:
    """
    Pictures are read on a thread of their own in their order, a bounded number ahead, and closing stops the reading
    at once without leaving the thread behind; a reading error reaches the user after the pictures before it.
    """

    def test_pictures_are_handed_over_in_their_order(self) -> None:
        pictures: CountedPictures = CountedPictures(25)
        with PictureReadAhead(pictures.generate(), 3) as read_ahead:
            names: list[str] = [picture.frame_key.path.name for picture in read_ahead]
        assert names == [f"{index}.png" for index in range(25)]
        assert pictures.reading_thread_names == {"picture-read-ahead"}
        assert pictures.is_closed
        assert not is_reading_thread_alive()

    def test_no_more_than_the_held_count_is_read_ahead(self) -> None:
        pictures: CountedPictures = CountedPictures(None)
        with PictureReadAhead(pictures.generate(), 4) as read_ahead:
            wait_until_read(pictures, 4)
            assert pictures.read_count == 4
            _ = next(read_ahead)
            wait_until_read(pictures, 5)
            assert pictures.read_count == 5

    def test_held_count_can_shrink_while_reading(self) -> None:
        pictures: CountedPictures = CountedPictures(None)
        with PictureReadAhead(pictures.generate(), 4) as read_ahead:
            wait_until_read(pictures, 4)
            read_ahead.hold_at_most(2)
            for _ in range(2):
                _ = next(read_ahead)
            time.sleep(0.05)
            assert pictures.read_count == 4
            _ = next(read_ahead)
            wait_until_read(pictures, 5)
            assert pictures.read_count == 5
            with pytest.raises(ValueError, match="held_count"):
                read_ahead.hold_at_most(0)

    def test_large_pictures_are_read_ahead_one_at_a_time(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(PictureReadAhead, "MAXIMUM_HELD_BYTES", 100)
        pictures: CountedPictures = CountedPictures(None, side=8)
        with PictureReadAhead(pictures.generate(), 4) as read_ahead:
            wait_until_read(pictures, 1)
            assert pictures.read_count == 1
            _ = next(read_ahead)
            wait_until_read(pictures, 2)
            assert pictures.read_count == 2

    def test_closing_stops_the_reading_without_taking_the_rest(self) -> None:
        pictures: CountedPictures = CountedPictures(None)
        read_ahead: PictureReadAhead = PictureReadAhead(pictures.generate(), 2)
        _ = next(read_ahead)
        read_ahead.close()
        assert pictures.is_closed
        assert not is_reading_thread_alive()
        assert pictures.read_count <= 3
        with pytest.raises(StopIteration):
            _ = next(read_ahead)

    def test_reading_error_follows_the_pictures_read_before_it(self) -> None:
        pictures: CountedPictures = CountedPictures(10, failing_after=3)
        taken: list[str] = []
        with PictureReadAhead(pictures.generate(), 2) as read_ahead, pytest.raises(OSError, match="disk went away"):
            taken.extend(picture.frame_key.path.name for picture in read_ahead)
        assert taken == ["0.png", "1.png", "2.png"]
        assert not is_reading_thread_alive()

    def test_held_count_must_be_positive(self) -> None:
        with pytest.raises(ValueError, match="held_count"):
            _ = PictureReadAhead(CountedPictures(1).generate(), 0)
