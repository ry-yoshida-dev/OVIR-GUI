import json
from collections.abc import Mapping
from pathlib import Path

import pytest
from PIL import Image

from ovir_gui.data_types import ImageSize
from ovir_gui.export import ExportFormat, ExportItem, ExportOptions, ExportReport, ResultExporter
from ovir_gui.export.placed_copies import PlacedCopies
from ovir_gui.media import FrameKey, MediaItem
from ovir_gui.results import ClassScore, FrameResult, LabelMode, PixelBox, RecognitionTask, RecognizedInstance

SIZE = ImageSize(32, 24)
CLASS_NAMES = ("cat", "dog")


class TestPlacedCopies:
    """
    A picture whose class changed leaves no copy in the folder of its earlier class when it is exported again.
    """

    @pytest.fixture
    def sources(self, tmp_path: Path) -> Path:
        directory: Path = tmp_path / "sources"
        directory.mkdir()
        for name in ("a", "b"):
            Image.new("RGB", (SIZE.width, SIZE.height)).save(directory / f"{name}.png")
        return directory

    @staticmethod
    def _export(
        sources: Path, directory: Path, classes: Mapping[str, tuple[str, ...]], is_cropped: bool = False
    ) -> ExportReport:
        task: RecognitionTask = RecognitionTask.DETECTION if is_cropped else RecognitionTask.CLASSIFICATION
        items: list[ExportItem] = [
            ExportItem(
                frame_key=FrameKey(sources / f"{name}.png"),
                result=FrameResult(
                    task=task,
                    image_size=SIZE,
                    instances=tuple(
                        RecognizedInstance(label, label, 0.8, PixelBox(6.0, 4.0, 20.0, 16.0), None) for label in labels
                    ),
                )
                if is_cropped
                else FrameResult(
                    task=task,
                    image_size=SIZE,
                    class_scores=tuple(ClassScore(label, 0.5, 0.0, label, None, None) for label in CLASS_NAMES),
                    native_label_mode=LabelMode.SINGLE_LABEL,
                ),
                labels=() if is_cropped else labels,
                seconds=None,
            )
            for name, labels in classes.items()
        ]
        media: dict[Path, MediaItem] = {item.frame_key.path: MediaItem.image(item.frame_key.path) for item in items}
        options: ExportOptions = ExportOptions(
            export_format=ExportFormat.CROPPED_OBJECTS if is_cropped else ExportFormat.CLASS_FOLDERS,
            output_directory=directory,
        )
        return ResultExporter(media, {}, True).write(items, task, options, CLASS_NAMES)

    @staticmethod
    def _pictures(directory: Path) -> set[str]:
        return {path.relative_to(directory).as_posix() for path in directory.rglob("*.png")}

    def test_changed_class_moves_the_copy(self, sources: Path, tmp_path: Path) -> None:
        directory: Path = tmp_path / "out"
        _ = self._export(sources, directory, {"a": ("cat",), "b": ("dog",)})
        report: ExportReport = self._export(sources, directory, {"a": ("dog",), "b": ("dog",)})
        assert self._pictures(directory) == {"dog/a.png", "dog/b.png"}
        assert not (directory / "cat").exists()
        assert (report.outdated_removed_count, report.outdated_kept_count) == (1, 0)
        assert (sources / "a.png").is_file()

    def test_changed_class_moves_the_crop(self, sources: Path, tmp_path: Path) -> None:
        directory: Path = tmp_path / "out"
        suffix_free: list[set[str]] = []
        for classes in ({"a": ("cat", "cat"), "b": ("cat",)}, {"a": ("dog",), "b": ()}):
            _ = self._export(sources, directory, classes, is_cropped=True)
            suffix_free.append(
                {path.relative_to(directory).with_suffix("").as_posix() for path in directory.glob("crops/*/*")}
            )
        assert suffix_free == [{"crops/cat/a_001", "crops/cat/a_002", "crops/cat/b_001"}, {"crops/dog/a_001"}]

    def test_pictures_not_exported_again_and_foreign_files_are_kept(self, sources: Path, tmp_path: Path) -> None:
        directory: Path = tmp_path / "out"
        _ = self._export(sources, directory, {"a": ("cat",)})
        _ = (directory / "cat" / "mine.png").write_bytes(b"mine")
        _ = self._export(sources, directory, {"b": ("dog",)})
        _ = self._export(sources, directory, {"a": ("dog",)})
        assert self._pictures(directory) == {"cat/mine.png", "dog/a.png", "dog/b.png"}

    def test_copy_changed_since_is_kept_and_told(self, sources: Path, tmp_path: Path) -> None:
        directory: Path = tmp_path / "out"
        _ = self._export(sources, directory, {"a": ("cat",)})
        _ = (directory / "cat" / "a.png").write_bytes(b"edited")
        report: ExportReport = self._export(sources, directory, {"a": ("dog",)})
        assert self._pictures(directory) == {"cat/a.png", "dog/a.png"}
        assert (report.outdated_removed_count, report.outdated_kept_count) == (0, 1)

    @pytest.mark.parametrize("name", ["../sources/a.png", "loose.png", "{sources}/b.png"])
    def test_list_naming_other_files_removes_nothing(self, name: str, sources: Path, tmp_path: Path) -> None:
        # The last name is absolute on every system.
        name = name.format(sources=sources.as_posix())
        directory: Path = tmp_path / "out"
        _ = self._export(sources, directory, {"a": ("cat",)})
        _ = (directory / "loose.png").write_bytes(b"mine")
        path: Path = directory / PlacedCopies.FILE_NAME
        document: dict[str, dict[str, dict[str, list[int]]]] = json.loads(path.read_text(encoding="utf-8"))
        status = (directory / name).stat()
        for files in document[ExportFormat.CLASS_FOLDERS.value].values():
            files[name] = [status.st_size, status.st_mtime_ns]
        _ = path.write_text(json.dumps(document), encoding="utf-8")
        report: ExportReport = self._export(sources, directory, {"a": ("cat",)})
        assert (directory / name).is_file()
        assert report.outdated_removed_count == 0

    @pytest.mark.parametrize("content", ["", "[]", '{"class_folders": 3}', "not json"])
    def test_damaged_list_is_written_anew(self, content: str, sources: Path, tmp_path: Path) -> None:
        directory: Path = tmp_path / "out"
        directory.mkdir()
        _ = (directory / PlacedCopies.FILE_NAME).write_text(content, encoding="utf-8")
        _ = self._export(sources, directory, {"a": ("cat",)})
        _ = self._export(sources, directory, {"a": ("dog",)})
        assert self._pictures(directory) == {"dog/a.png"}
