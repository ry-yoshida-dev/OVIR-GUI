import os
from pathlib import Path

from ovir_gui.storage import PlaybackStore


class TestPlaybackStore:
    """
    Playable copies are keyed by the source file, so a changed source never gets a stale copy.
    """

    def test_missing_copy_is_not_found(self, tmp_path: Path) -> None:
        source: Path = tmp_path / "clip.mov"
        _ = source.write_bytes(b"video")
        assert PlaybackStore(tmp_path / "data").existing(source) is None

    def test_written_copy_is_found(self, tmp_path: Path) -> None:
        source: Path = tmp_path / "clip.mov"
        _ = source.write_bytes(b"video")
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        copy: Path = store.path_of(source)
        copy.parent.mkdir(parents=True)
        _ = copy.write_bytes(b"copy")
        assert store.existing(source) == copy

    def test_changed_source_gets_another_copy(self, tmp_path: Path) -> None:
        source: Path = tmp_path / "clip.mov"
        _ = source.write_bytes(b"video")
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        first: Path = store.path_of(source)
        _ = source.write_bytes(b"edited video")
        os.utime(source, ns=(source.stat().st_atime_ns, source.stat().st_mtime_ns + 1_000_000_000))
        assert store.path_of(source) != first

    def test_unreadable_source_has_no_copy(self, tmp_path: Path) -> None:
        assert PlaybackStore(tmp_path / "data").existing(tmp_path / "missing.mov") is None

    def test_least_recently_played_copies_go_first(self, tmp_path: Path) -> None:
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        copies: list[Path] = [self._copy_of(store, tmp_path / f"clip{index}.mov", 100, index) for index in range(3)]
        store.mark_played(copies[0])
        assert store.keep_within(250, ()) == 1
        assert [copy.exists() for copy in copies] == [True, False, True]

    def test_playing_a_copy_keeps_the_version_browsers_seek_in(self, tmp_path: Path) -> None:
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        copy: Path = self._copy_of(store, tmp_path / "clip.mov", 100, 0)
        written_time: int = copy.stat().st_mtime_ns
        store.mark_played(copy)
        assert copy.stat().st_mtime_ns == written_time

    def test_only_partial_copies_nothing_writes_to_any_more_are_abandoned(self, tmp_path: Path) -> None:
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        copy: Path = self._copy_of(store, tmp_path / "clip.mov", 100, 0)
        abandoned: Path = copy.with_name(f".{copy.name}.partial.mp4")
        _ = abandoned.write_bytes(b"x")
        os.utime(abandoned, (1_000_000, 1_000_000))
        written: Path = copy.with_name(".other.mp4.partial.mp4")
        _ = written.write_bytes(b"x")
        assert store.remove_abandoned_partials() == 1
        assert not abandoned.exists()
        assert written.exists()
        assert copy.exists()

    def test_copies_of_kept_videos_stay_beyond_the_limit(self, tmp_path: Path) -> None:
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        sources: list[Path] = [tmp_path / f"clip{index}.mov" for index in range(2)]
        copies: list[Path] = [self._copy_of(store, source, 100, index) for index, source in enumerate(sources)]
        assert store.keep_within(50, (sources[0], tmp_path / "missing.mov")) == 1
        assert [copy.exists() for copy in copies] == [True, False]

    def test_partial_copies_are_never_deleted(self, tmp_path: Path) -> None:
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        copy: Path = self._copy_of(store, tmp_path / "clip.mov", 100, 0)
        partial: Path = copy.with_name(f".{copy.name}.partial.mp4")
        _ = partial.write_bytes(b"x" * 100)
        assert store.keep_within(0, ()) == 1
        assert partial.exists()

    def test_copies_within_the_limit_stay(self, tmp_path: Path) -> None:
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        copy: Path = self._copy_of(store, tmp_path / "clip.mov", 100, 0)
        assert store.keep_within(100, ()) == 0
        assert copy.exists()
        assert PlaybackStore(tmp_path / "empty").keep_within(0, ()) == 0

    def test_discarding_deletes_the_copy_of_a_video(self, tmp_path: Path) -> None:
        store: PlaybackStore = PlaybackStore(tmp_path / "data")
        source: Path = tmp_path / "clip.mov"
        copy: Path = self._copy_of(store, source, 10, 0)
        store.discard(source)
        assert not copy.exists()
        store.discard(source)
        store.discard(tmp_path / "missing.mov")

    @staticmethod
    def _copy_of(store: PlaybackStore, source: Path, size: int, played_second: int) -> Path:
        _ = source.write_bytes(source.name.encode())
        copy: Path = store.path_of(source)
        copy.parent.mkdir(parents=True, exist_ok=True)
        _ = copy.write_bytes(b"x" * size)
        os.utime(copy, (1_000_000 + played_second, 1_000_000 + played_second))
        return copy
