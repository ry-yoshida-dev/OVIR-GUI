import os
from pathlib import Path

import pytest

from ovir_gui.web.previews.cache import PicturePreviewCache
from ovir_gui.web.previews.file_versions import FileVersions


class TestFileVersions:
    """Versions of the open files are read once and again only after the refresh interval."""

    @pytest.fixture
    def photo_path(self, tmp_path: Path) -> Path:
        path: Path = tmp_path / "photo.jpg"
        path.write_bytes(b"first")
        return path

    def test_a_version_is_read_once_within_the_interval(self, photo_path: Path) -> None:
        versions: FileVersions = FileVersions()
        first: str | None = versions.versions_of([photo_path])[photo_path]
        assert first == PicturePreviewCache.version_of(photo_path)
        self._change(photo_path)
        assert versions.versions_of([photo_path])[photo_path] == first

    def test_every_version_is_read_again_after_the_interval(
        self, photo_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        versions: FileVersions = FileVersions()
        first: str | None = versions.versions_of([photo_path])[photo_path]
        self._change(photo_path)
        monkeypatch.setattr(FileVersions, "REFRESH_SECONDS", 0.0)
        assert versions.versions_of([photo_path])[photo_path] not in {first, None}

    def test_a_new_file_is_read_within_the_interval(self, photo_path: Path, tmp_path: Path) -> None:
        versions: FileVersions = FileVersions()
        _ = versions.versions_of([photo_path])
        other_path: Path = tmp_path / "other.jpg"
        other_path.write_bytes(b"other")
        assert versions.versions_of([photo_path, other_path])[other_path] == PicturePreviewCache.version_of(other_path)

    def test_a_missing_file_has_no_version(self, tmp_path: Path) -> None:
        missing_path: Path = tmp_path / "missing.jpg"
        assert FileVersions().versions_of([missing_path])[missing_path] is None

    @staticmethod
    def _change(path: Path) -> None:
        path.write_bytes(b"second, longer")
        status: os.stat_result = path.stat()
        os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns + 1_000_000_000))
