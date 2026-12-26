import os
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np
import pytest

from ovir_gui.workspace import OpenedMedia


class TestOpenedMedia:
    """
    Files are found and read apart from the workspace, counting missing paths, open files and unreadable files.
    """

    def test_folder_is_read_with_missing_known_and_unreadable_paths(self, tmp_path: Path) -> None:
        folder: Path = tmp_path / "pictures"
        folder.mkdir()
        for name in ("a.png", "b.png"):
            _ = cv2.imwrite(str(folder / name), np.zeros((8, 8, 3), dtype=np.uint8))
        (folder / "broken.mp4").write_bytes(b"not a video")
        opened: OpenedMedia = OpenedMedia.read([folder, tmp_path / "unplugged.png"], {(folder / "a.png").resolve()})
        assert [item.path.name for item in opened.items] == ["b.png"]
        assert opened.collection.duplicate_count == 1
        assert opened.missing_count == 1
        assert len(opened.unreadable) == 1
        assert opened.unreadable[0].startswith("broken.mp4")

    def test_path_that_may_not_be_looked_at_costs_only_itself(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        folder: Path = tmp_path / "pictures"
        folder.mkdir()
        for name in ("a.png", "locked.png"):
            _ = cv2.imwrite(str(folder / name), np.zeros((8, 8, 3), dtype=np.uint8))
        locked: Path = folder / "locked.png"
        stat: Callable[..., os.stat_result] = Path.stat

        def guarded(path: Path, *, follow_symlinks: bool = True) -> os.stat_result:
            if path.name == "locked.png":
                raise PermissionError(13, "Permission denied", str(path))
            return stat(path, follow_symlinks=follow_symlinks)

        monkeypatch.setattr(Path, "stat", guarded)
        for paths in ([folder], [folder / "a.png", locked]):
            opened: OpenedMedia = OpenedMedia.read(paths, ())
            assert [item.path.name for item in opened.items] == ["a.png"]
            assert opened.missing_count == 0
            assert len(opened.unreadable) == 1
            assert opened.unreadable[0].startswith("locked.png")
