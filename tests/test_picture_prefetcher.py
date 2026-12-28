import threading
from collections.abc import Generator
from pathlib import Path

import pytest
from observed_condition import ObservedCondition
from PIL import Image

from ovir_gui.media import FrameKey, LoadedPicture, MediaStamp, PicturePrefetcher
from ovir_gui.media.loading import prefetcher as prefetcher_module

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


def observed_reading(monkeypatch: pytest.MonkeyPatch) -> ObservedCondition:
    """
    Let the next prefetcher tell when its reading thread is parked, i.e. waits for room and reads nothing more.
    """
    condition: ObservedCondition = ObservedCondition("picture-prefetcher")
    monkeypatch.setattr(prefetcher_module, "Condition", lambda: condition)
    return condition


def is_reading_thread_alive() -> bool:
    return any(thread.name == "picture-prefetcher" for thread in threading.enumerate())


class TestPicturePrefetcher:
    """
    Pictures are read on a thread of their own in their order, a bounded number ahead, and closing stops the reading
    at once without leaving the thread behind; a reading error reaches the user after the pictures before it.
    """

    def test_pictures_are_handed_over_in_their_order(self) -> None:
        pictures: CountedPictures = CountedPictures(25)
        with PicturePrefetcher(pictures.generate(), 3) as prefetcher:
            names: list[str] = [picture.frame_key.path.name for picture in prefetcher]
        assert names == [f"{index}.png" for index in range(25)]
        assert pictures.reading_thread_names == {"picture-prefetcher"}
        assert pictures.is_closed
        assert not is_reading_thread_alive()

    def test_no_more_than_the_held_count_is_read_ahead(self, monkeypatch: pytest.MonkeyPatch) -> None:
        reading: ObservedCondition = observed_reading(monkeypatch)
        pictures: CountedPictures = CountedPictures(None)
        with PicturePrefetcher(pictures.generate(), 4) as prefetcher:
            reading.wait_until_parked(1)
            assert pictures.read_count == 4
            _ = next(prefetcher)
            reading.wait_until_parked(2)
            assert pictures.read_count == 5

    def test_held_count_can_shrink_while_reading(self, monkeypatch: pytest.MonkeyPatch) -> None:
        reading: ObservedCondition = observed_reading(monkeypatch)
        pictures: CountedPictures = CountedPictures(None)
        with PicturePrefetcher(pictures.generate(), 4) as prefetcher:
            reading.wait_until_parked(1)
            # Every step wakes the parked reading thread once; it parks again without reading while 2 or more wait.
            prefetcher.hold_at_most(2)
            reading.wait_until_parked(2)
            for parked_count in (3, 4):
                _ = next(prefetcher)
                reading.wait_until_parked(parked_count)
            assert pictures.read_count == 4
            _ = next(prefetcher)
            reading.wait_until_parked(5)
            assert pictures.read_count == 5
            with pytest.raises(ValueError, match="held_count"):
                prefetcher.hold_at_most(0)

    def test_large_pictures_are_read_ahead_one_at_a_time(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(PicturePrefetcher, "MAXIMUM_HELD_BYTES", 100)
        reading: ObservedCondition = observed_reading(monkeypatch)
        pictures: CountedPictures = CountedPictures(None, side=8)
        with PicturePrefetcher(pictures.generate(), 4) as prefetcher:
            reading.wait_until_parked(1)
            assert pictures.read_count == 1
            _ = next(prefetcher)
            reading.wait_until_parked(2)
            assert pictures.read_count == 2

    def test_closing_stops_the_reading_without_taking_the_rest(self) -> None:
        pictures: CountedPictures = CountedPictures(None)
        prefetcher: PicturePrefetcher = PicturePrefetcher(pictures.generate(), 2)
        _ = next(prefetcher)
        prefetcher.close()
        assert pictures.is_closed
        assert not is_reading_thread_alive()
        assert pictures.read_count <= 3
        with pytest.raises(StopIteration):
            _ = next(prefetcher)

    def test_reading_error_follows_the_pictures_read_before_it(self) -> None:
        pictures: CountedPictures = CountedPictures(10, failing_after=3)
        taken: list[str] = []
        with PicturePrefetcher(pictures.generate(), 2) as prefetcher, pytest.raises(OSError, match="disk went away"):
            taken.extend(picture.frame_key.path.name for picture in prefetcher)
        assert taken == ["0.png", "1.png", "2.png"]
        assert not is_reading_thread_alive()

    def test_held_count_must_be_positive(self) -> None:
        with pytest.raises(ValueError, match="held_count"):
            _ = PicturePrefetcher(CountedPictures(1).generate(), 0)
