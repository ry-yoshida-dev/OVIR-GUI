from pathlib import Path

import pytest
from fake_recognizer_session import FakeRecognizerSession
from manual_task_scheduler import ManualTaskScheduler

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.media import FrameKey
from ovir_gui.prompting import ExemplarBox, PicturePrompts
from ovir_gui.results import RecognitionTask
from ovir_gui.storage import (
    ClassThresholdStore,
    LabelModeStore,
    LicenseConsentStore,
    PicturePromptStore,
    Session,
    SessionStore,
    TextTemplateStore,
)
from ovir_gui.workspace import StatusMessage, Workspace, WorkspaceStores

DAMAGED_CONTENTS: tuple[bytes, ...] = (b'{"media": [', b"[1, 2]", b"\xff\xfe", b"[" * 100_000)


class TestDamagedSettings:
    """
    A damaged settings file of the data directory reads as absent, so the application starts with the defaults.
    """

    @pytest.mark.parametrize("content", DAMAGED_CONTENTS)
    def test_damaged_session_reads_as_empty(self, tmp_path: Path, content: bytes) -> None:
        _ = (tmp_path / SessionStore.FILE_NAME).write_bytes(content)
        assert SessionStore(tmp_path).load() == Session()

    @pytest.mark.parametrize("content", DAMAGED_CONTENTS)
    def test_damaged_preferences_read_as_absent(self, tmp_path: Path, content: bytes) -> None:
        for name in (LabelModeStore.FILE_NAME, TextTemplateStore.FILE_NAME, LicenseConsentStore.FILE_NAME):
            _ = (tmp_path / name).write_bytes(content)
        assert LabelModeStore(tmp_path).load() is None
        assert TextTemplateStore(tmp_path).load() is None
        assert LicenseConsentStore(tmp_path).load() == frozenset()

    @pytest.mark.parametrize("content", DAMAGED_CONTENTS)
    def test_damaged_task_settings_keep_their_defaults(self, tmp_path: Path, content: bytes) -> None:
        defaults = ClassThresholdStore(tmp_path / "empty").load()
        _ = (tmp_path / ClassThresholdStore.FILE_NAME).write_bytes(content)
        assert ClassThresholdStore(tmp_path).load() == defaults

    def test_next_save_replaces_a_damaged_file(self, tmp_path: Path) -> None:
        _ = (tmp_path / TextTemplateStore.FILE_NAME).write_bytes(b"{")
        TextTemplateStore(tmp_path).save(("a photo of {}",))
        assert TextTemplateStore(tmp_path).load() == ("a photo of {}",)

    def test_damaged_classes_are_kept_beside_the_default_ones(self, tmp_path: Path) -> None:
        saved: Path = tmp_path / "last_classes_detection.ovirset"
        _ = saved.write_bytes(b"not an archive")
        box: ExemplarBox = ExemplarBox(FrameKey(tmp_path / "a.png"), "zebra", 0.0, 0.0, 5.0, 5.0)
        PicturePromptStore(tmp_path).save({RecognitionTask.DETECTION: PicturePrompts(exemplars=(box,))})
        drawn: bytes = (tmp_path / PicturePromptStore.FILE_NAME).read_bytes()
        workspace: Workspace = Workspace(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(tmp_path),
            ManualTaskScheduler(),
            FakeRecognizerSession(),
        )
        try:
            assert workspace.class_names
            [kept] = list(tmp_path.glob("last_classes_detection.ovirset.unreadable-*"))
            assert kept.read_bytes() == b"not an archive"
            warning: StatusMessage | None = workspace.notifier.warning
            assert warning is not None and kept.name in warning.text
            [drawings] = list(tmp_path.glob("picture_prompts.json.unreadable-*"))
            assert drawings.read_bytes() == drawn
            assert drawings.name in warning.text
        finally:
            workspace.stop()
            _ = workspace.wait_until_stopped(10.0)
