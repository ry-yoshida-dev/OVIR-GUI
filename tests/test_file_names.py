from pathlib import Path

from file_handler import FileNameSanitizer

from ovir_gui.storage import PlaybackStore
from ovir_gui.vocabulary import ClassDefinition, ClassListFile


class TestFileNames:
    """
    Names taken from sources and classes stay usable as files, and class lists from other editors are read.
    """

    def test_playable_copy_of_a_long_name_can_be_written(self, tmp_path: Path) -> None:
        source: Path = tmp_path / f"{'長' * 80}.mov"
        _ = source.write_bytes(b"video")
        copy: Path = PlaybackStore(tmp_path / "data").path_of(source)
        copy.parent.mkdir(parents=True)
        _ = copy.with_name(f".{copy.name}.partial").write_bytes(b"copy")

    def test_class_names_become_folder_names(self) -> None:
        assert FileNameSanitizer.cleaned("cat") == "cat"
        assert FileNameSanitizer.is_plain(FileNameSanitizer.cleaned("a/b?"))
        assert FileNameSanitizer.is_plain(FileNameSanitizer.cleaned(".."))

    def test_class_list_with_a_byte_order_mark_is_read(self, tmp_path: Path) -> None:
        path: Path = tmp_path / "classes.txt"
        _ = path.write_text("車: car, suv\ndog\n", encoding="utf-8-sig")
        assert ClassListFile(path).read() == (
            ClassDefinition("車", ("car", "suv")),
            ClassDefinition("dog", ("dog",)),
        )
