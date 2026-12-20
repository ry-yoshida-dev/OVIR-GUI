import io
from pathlib import Path

from ovir_gui.storage import UploadStore


class TestUploadStore:
    """
    Uploads are streamed to disk; the same content reuses its stored copy and other content of the same name is
    numbered.
    """

    def test_same_content_reuses_the_stored_copy(self, tmp_path: Path) -> None:
        store: UploadStore = UploadStore(tmp_path)
        first: Path = store.save("folder/clip.mov", io.BytesIO(b"video"))
        second: Path = store.save("folder/clip.mov", io.BytesIO(b"video"))
        assert first == second == tmp_path / "uploads" / "folder" / "clip.mov"
        assert first.read_bytes() == b"video"
        assert sorted(path.name for path in first.parent.iterdir()) == ["clip.mov"]

    def test_other_content_of_the_same_name_is_numbered(self, tmp_path: Path) -> None:
        store: UploadStore = UploadStore(tmp_path)
        first: Path = store.save("clip.mov", io.BytesIO(b"video"))
        second: Path = store.save("clip.mov", io.BytesIO(b"other video"))
        assert second == first.with_name("clip-1.mov")
        assert second.read_bytes() == b"other video"
        assert sorted(path.name for path in first.parent.iterdir()) == ["clip-1.mov", "clip.mov"]

    def test_content_larger_than_a_chunk_is_stored_whole(self, tmp_path: Path) -> None:
        content: bytes = bytes(range(256)) * (UploadStore.CHUNK_BYTE_COUNT // 256 + 7)
        stored: Path = UploadStore(tmp_path).save("large.mov", io.BytesIO(content))
        assert stored.read_bytes() == content

    def test_stored_files_leave_out_partial_files(self, tmp_path: Path) -> None:
        store: UploadStore = UploadStore(tmp_path)
        stored: Path = store.save("folder/clip.mov", io.BytesIO(b"video"))
        _ = (stored.parent / ".clip-2.mov.partial").write_bytes(b"half")
        assert store.stored_files() == (stored.resolve(),)

    def test_nothing_is_stored_before_the_first_upload(self, tmp_path: Path) -> None:
        assert UploadStore(tmp_path).stored_files() == ()

    def test_deleting_removes_the_emptied_folders_only(self, tmp_path: Path) -> None:
        store: UploadStore = UploadStore(tmp_path)
        inner: Path = store.save("outer/inner/clip.mov", io.BytesIO(b"video")).resolve()
        kept: Path = store.save("outer/kept.mov", io.BytesIO(b"kept")).resolve()
        store.delete((inner,))
        assert not inner.parent.exists()
        assert kept.is_file()
        store.delete((kept,))
        assert store.directory.is_dir()
        assert not any(store.directory.iterdir())

    def test_files_outside_the_folder_are_not_deleted(self, tmp_path: Path) -> None:
        store: UploadStore = UploadStore(tmp_path / "data")
        _ = store.save("clip.mov", io.BytesIO(b"video"))
        outside: Path = tmp_path / "outside.mov"
        _ = outside.write_bytes(b"other")
        store.delete((outside.resolve(), store.directory.resolve() / "missing.mov"))
        assert outside.is_file()

    def test_drive_letters_in_the_name_stay_inside_the_folder(self, tmp_path: Path) -> None:
        stored: Path = UploadStore(tmp_path).save("D:\\evil.png", io.BytesIO(b"picture"))
        assert stored == tmp_path / "uploads" / "D_" / "evil.png"
