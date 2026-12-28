from pathlib import Path

import cv2
import numpy as np
import pytest
from manual_task_scheduler import ManualTaskScheduler

from ovir_gui.inference import DeviceAvailability, LicenseConsent, ModelSelector, PresetCatalog
from ovir_gui.media import MediaCollection
from ovir_gui.result_library import ResultLibrary
from ovir_gui.results import RecognitionTask
from ovir_gui.storage import ResultsSnapshot, SessionMedia
from ovir_gui.workspace import (
    DeferredSaver,
    MediaList,
    RecognitionSettings,
    SavedResults,
    SessionMapper,
    StatusNotifier,
    WorkingState,
    WorkspaceStores,
)


class TestMediaList:
    """
    Files are added only after they are read off the owning thread, waiters run once every opening finished, files
    opened for a task that is no longer shown are dropped, closing the shown file shows the next remaining one, and
    opening and closing are undone and redone in place, and every recorded change tells which files each task can
    still bring back.
    """

    @pytest.fixture(autouse=True)
    def media_list(self, tmp_path: Path) -> MediaList:
        self.media_directory: Path = tmp_path / "media"
        self.media_directory.mkdir()
        for name in ("a.png", "b.png", "c.png"):
            _ = cv2.imwrite(str(self.media_directory / name), np.zeros((8, 8, 3), dtype=np.uint8))
        self.scheduler: ManualTaskScheduler = ManualTaskScheduler()
        self.working: WorkingState = WorkingState()
        self.settings: RecognitionSettings = RecognitionSettings(RecognitionTask.DETECTION)
        self.notifier: StatusNotifier = StatusNotifier()
        self.shown: list[tuple[Path, int | None]] = []
        self.resume_count: int = 0
        self.changed_count: int = 0
        self.released: list[dict[RecognitionTask, frozenset[Path]]] = []
        stores: WorkspaceStores = WorkspaceStores.in_directory(tmp_path / "data")
        results_saver: DeferredSaver[ResultsSnapshot] = DeferredSaver(
            self.scheduler,
            0.0,
            lambda: stores.results_store.snapshot(ResultLibrary()),
            stores.results_store.write,
            lambda error: None,
        )
        self.session: SessionMapper = SessionMapper(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            LicenseConsent(),
            stores.session_store,
            self.notifier,
            self.working,
            self.settings,
        )
        self.media_list: MediaList = MediaList(
            self.scheduler,
            self.working,
            self.settings,
            self.session,
            self.notifier,
            SavedResults(stores.results_store, ResultLibrary(), results_saver, self.notifier),
            lambda path, frame_index: self.shown.append((path, frame_index)),
            self._resume,
            self._changed,
            self.released.append,
        )
        return self.media_list

    def _resume(self) -> None:
        self.resume_count += 1

    def _changed(self) -> None:
        self.changed_count += 1

    def _open_all(self) -> None:
        self.media_list.open_paths([self.media_directory])
        self.scheduler.run_blocking_work()

    def test_files_are_added_after_they_are_read(self) -> None:
        self.media_list.open_paths([self.media_directory])
        assert self.working.media == {}
        self.scheduler.run_blocking_work()
        assert [path.name for path in self.working.media] == ["a.png", "b.png", "c.png"]
        assert self.working.current_key is not None
        assert self.working.current_key.path.name == "a.png"
        assert self.resume_count == 1
        assert self.notifier.status_message.startswith("Added 3 images")
        assert self.notifier.warning is None

    def test_unreadable_file_is_warned_about(self) -> None:
        _ = (self.media_directory / "broken.mp4").write_bytes(b"no video")
        self._open_all()
        assert self.notifier.warning is not None
        assert "could not open broken.mp4" in self.notifier.warning.text

    def test_file_whose_name_is_not_unicode_is_left_out_with_a_warning(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert not MediaCollection.is_nameable(self.media_directory / b"\x89\xe6.png".decode(errors="surrogateescape"))
        assert MediaCollection.is_nameable(self.media_directory / "道.png")
        # Only Linux lets such a file be created, so another one is declared to be one.
        _ = cv2.imwrite(str(self.media_directory / "refused.png"), np.zeros((8, 8, 3), dtype=np.uint8))
        monkeypatch.setattr(MediaCollection, "is_nameable", lambda path: path.name != "refused.png")
        self._open_all()
        assert [path.name for path in self.working.media] == ["a.png", "b.png", "c.png"]
        assert self.notifier.warning is not None
        assert "1 file skipped, as the name is not valid UTF-8" in self.notifier.warning.text

    def test_waiter_runs_at_once_when_nothing_is_opening(self) -> None:
        calls: list[str] = []
        self.media_list.when_opened(lambda: calls.append("done"))
        assert calls == ["done"]

    def test_waiter_runs_once_every_opening_finished(self) -> None:
        calls: list[str] = []
        self.media_list.open_paths([self.media_directory / "a.png"])
        self.media_list.open_paths([self.media_directory / "b.png"])
        self.media_list.when_opened(lambda: calls.append("done"))
        assert calls == []
        self.scheduler.run_blocking_work()
        assert calls == ["done"]
        assert len(self.working.media) == 2

    def test_files_opened_for_a_task_no_longer_shown_are_dropped(self) -> None:
        calls: list[str] = []
        self.media_list.open_paths([self.media_directory])
        self.media_list.when_opened(lambda: calls.append("done"))
        self.settings.task = RecognitionTask.CLASSIFICATION
        self.scheduler.run_blocking_work()
        assert self.working.media == {}
        assert calls == ["done"]
        assert "task changed" in self.notifier.status_message
        assert self.notifier.warning is self.notifier.status

    def test_already_open_files_are_not_added_again(self) -> None:
        self._open_all()
        self._open_all()
        assert len(self.working.media) == 3
        assert self.notifier.status_message.startswith("No new images or videos found")

    def test_closing_the_shown_file_shows_the_next_remaining_one(self) -> None:
        self._open_all()
        paths: list[Path] = list(self.working.media)
        self.media_list.close(paths[:2])
        assert list(self.working.media) == paths[2:]
        assert self.working.current_key is not None
        assert self.working.current_key.path == paths[2]
        assert self.changed_count == 1

    def test_closing_files_that_are_not_open_does_nothing(self) -> None:
        self._open_all()
        self.media_list.close([self.media_directory / "missing.png"])
        assert len(self.working.media) == 3
        assert self.changed_count == 0

    def test_undoing_a_close_puts_the_files_back_where_they_were(self) -> None:
        self._open_all()
        paths: list[Path] = list(self.working.media)
        self.media_list.close([paths[0], paths[2]])
        assert self.media_list.undo_description == "closing 2 files"
        self.media_list.undo()
        assert list(self.working.media) == paths
        assert self.working.current_key is not None
        assert self.working.current_key.path == paths[0]
        assert self.notifier.status_message == "Undid closing 2 files."
        assert self.media_list.redo_description == "closing 2 files"

    def test_redoing_a_close_closes_the_files_again(self) -> None:
        self._open_all()
        paths: list[Path] = list(self.working.media)
        self.media_list.close(paths[:1])
        self.media_list.undo()
        self.media_list.redo()
        assert list(self.working.media) == paths[1:]
        assert self.media_list.redo_description is None

    def test_undoing_an_opening_closes_the_added_files(self) -> None:
        self.media_list.open_paths([self.media_directory / "a.png"])
        self.scheduler.run_blocking_work()
        self.media_list.open_paths([self.media_directory / "b.png", self.media_directory / "c.png"])
        self.scheduler.run_blocking_work()
        assert self.media_list.undo_description == "opening 2 files"
        self.media_list.undo()
        assert [path.name for path in self.working.media] == ["a.png"]
        assert self.working.current_key is not None
        assert self.working.current_key.path.name == "a.png"

    def test_a_new_change_forgets_the_undone_ones(self) -> None:
        self._open_all()
        paths: list[Path] = list(self.working.media)
        self.media_list.close(paths[:1])
        self.media_list.undo()
        self.media_list.close(paths[1:2])
        assert self.media_list.redo_description is None
        with pytest.raises(IndexError):
            self.media_list.redo()

    def test_changes_of_another_task_are_not_undone(self) -> None:
        self._open_all()
        self.media_list.close(list(self.working.media)[:1])
        self.settings.task = RecognitionTask.CLASSIFICATION
        assert self.media_list.undo_description is None
        with pytest.raises(IndexError):
            self.media_list.undo()

    def test_closed_files_are_released_once_undoing_cannot_bring_them_back(self) -> None:
        self._open_all()
        a_path, b_path, c_path = self.working.media
        self.media_list.close([a_path])
        assert self.released[-1][RecognitionTask.DETECTION] == {a_path, b_path, c_path}
        self.working.switch_media(RecognitionTask.DETECTION, RecognitionTask.CLASSIFICATION)
        self.settings.task = RecognitionTask.CLASSIFICATION
        self.media_list.open_paths([a_path])
        self.scheduler.run_blocking_work()
        assert self.released[-1][RecognitionTask.DETECTION] == {b_path, c_path}
        assert self.released[-1][RecognitionTask.CLASSIFICATION] == {a_path}

    def _remember(self, paths: list[Path]) -> None:
        self.session._unopened_media[RecognitionTask.DETECTION] = SessionMedia(tuple(paths), paths[0], None)

    def _remembered(self) -> tuple[Path, ...]:
        return self.session.session().media[RecognitionTask.DETECTION].paths

    def test_files_of_a_disconnected_drive_stay_remembered_until_the_user_opens_or_closes_files(self) -> None:
        drive: Path = self.media_directory.parent / "drive"
        away: list[Path] = [drive / "x.png", drive / "y.png"]
        self._remember([*away, self.media_directory / "a.png", self.media_directory / "deleted.png"])
        self.media_list.restore_session()
        self.scheduler.run_blocking_work()
        [opened] = self.working.media
        assert opened.name == "a.png"
        assert self._remembered() == (*away, opened)
        self.media_list.close([opened])
        assert self._remembered() == ()

    def test_files_are_opened_once_their_drive_is_connected_again(self) -> None:
        drive: Path = self.media_directory.parent / "drive"
        self._remember([drive / "a.png"])
        self.media_list.restore_session()
        self.scheduler.run_blocking_work()
        assert "cannot be reached now" in self.notifier.status_message
        assert self._remembered() == (drive / "a.png",)
        _ = self.media_directory.rename(drive)
        self.media_list.restore_session()
        self.scheduler.run_blocking_work()
        assert [path.name for path in self.working.media] == ["a.png"]
