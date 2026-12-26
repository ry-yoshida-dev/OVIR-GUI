import errno
import json
import os
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from counted_cancel_progress import CountedCancelProgress
from PIL import Image
from video_handler import OpenCVVideoWriter

from ovir_gui.data_types import ImageSize
from ovir_gui.export import (
    CropOptions,
    ExportCancelled,
    ExportFailed,
    ExportFormat,
    ExportItem,
    ExportOptions,
    ExportProgress,
    ExportReport,
    LabelPreview,
    LabelPreviewer,
    ResultExporter,
)
from ovir_gui.export.pictures.files import PictureFiles
from ovir_gui.export.pictures.names import PictureNames
from ovir_gui.export.pictures.targets import ExportTargets
from ovir_gui.export.placed_copies import PlacedCopies
from ovir_gui.export.writers.annotated_image import AnnotatedImageWriter
from ovir_gui.media import FrameKey, MediaItem
from ovir_gui.results import (
    ClassScore,
    FrameResult,
    InstanceMask,
    LabelMode,
    PixelBox,
    RecognitionTask,
    RecognizedInstance,
)

WIDTH: int = 32
HEIGHT: int = 24
CLASS_NAMES: tuple[str, ...] = ("車", "dog")
DETECTION: RecognitionTask = RecognitionTask.DETECTION


class TestExportPictures:
    """
    Every format writes every picture under a name of its own, reports the unreadable ones and keeps foreign files.
    """

    @staticmethod
    def _image(path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (WIDTH, HEIGHT), (40, 80, 120)).save(path)
        return path

    @staticmethod
    def _video(path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        writer: cv2.VideoWriter = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (WIDTH, HEIGHT))
        for index in range(3):
            writer.write(np.full((HEIGHT, WIDTH, 3), index * 60, dtype=np.uint8))
        writer.release()
        return path

    @staticmethod
    def _item(frame_key: FrameKey, task: RecognitionTask) -> ExportItem:
        size: ImageSize = ImageSize(WIDTH, HEIGHT)
        if task is RecognitionTask.CLASSIFICATION:
            scores: tuple[ClassScore, ...] = tuple(
                ClassScore(
                    class_name=name, score=score, logit=0.0, matched_prompt=name, similarity=None, matched_template=None
                )
                for name, score in zip(CLASS_NAMES, (0.9, 0.2), strict=True)
            )
            return ExportItem(
                frame_key=frame_key,
                result=FrameResult(
                    task=task, image_size=size, class_scores=scores, native_label_mode=LabelMode.SINGLE_LABEL
                ),
                labels=("車",),
                seconds=None,
            )
        mask: InstanceMask | None = None
        if task is RecognitionTask.SEGMENTATION:
            dense: np.ndarray = np.zeros((HEIGHT, WIDTH), dtype=np.bool_)
            dense[4:16, 6:20] = True
            mask = InstanceMask.from_dense(dense)
        instance: RecognizedInstance = RecognizedInstance("車", "car", 0.8, PixelBox(6.0, 4.0, 20.0, 16.0), mask)
        return ExportItem(
            frame_key=frame_key,
            result=FrameResult(task=task, image_size=size, instances=(instance,)),
            labels=(),
            seconds=None,
        )

    @classmethod
    def _export(
        cls,
        keys: Sequence[FrameKey],
        export_format: ExportFormat,
        task: RecognitionTask,
        directory: Path,
        is_annotated: bool = False,
        progress: ExportProgress | None = None,
    ) -> ExportReport:
        media: dict[Path, MediaItem] = {
            key.path: MediaItem.open(key.path) if key.frame_index is not None else MediaItem.image(key.path)
            for key in keys
        }
        options: ExportOptions = ExportOptions(
            export_format=export_format,
            output_directory=directory,
            is_annotated_image_saved=is_annotated,
            is_annotated_video_saved=is_annotated and any(key.frame_index is not None for key in keys),
        )
        return ResultExporter(media, {"車": "#ff0000"}, True).write(
            [cls._item(key, task) for key in keys], task, options, CLASS_NAMES, progress
        )

    @staticmethod
    def _contents(directory: Path) -> dict[str, bytes]:
        return {
            path.relative_to(directory).as_posix(): path.read_bytes()
            for path in directory.rglob("*")
            if path.is_file() and path.name != PlacedCopies.FILE_NAME
        }

    @pytest.mark.parametrize(
        ("export_format", "task"),
        [(export_format, task) for export_format in ExportFormat for task in sorted(export_format.tasks, key=str)],
    )
    def test_pictures_sharing_a_name_are_all_written(
        self, export_format: ExportFormat, task: RecognitionTask, tmp_path: Path
    ) -> None:
        keys: list[FrameKey] = [
            FrameKey(self._image(tmp_path / "cam1" / "道1.jpg")),
            FrameKey(self._image(tmp_path / "cam2" / "道1.jpg")),
            FrameKey(self._image(tmp_path / "cam3" / "道1.png")),
            FrameKey(self._video(tmp_path / "cam1" / "clip.mp4"), 0),
            FrameKey(self._video(tmp_path / "cam2" / "clip.mp4"), 0),
        ]
        sources: dict[str, bytes] = {
            name: content for name, content in self._contents(tmp_path).items() if name.startswith("cam")
        }
        directory: Path = tmp_path / "out"
        report: ExportReport = self._export(keys, export_format, task, directory, is_annotated=True)
        assert report.picture_count == len(keys)
        assert report.skipped_count == 0
        assert report.annotated_count == len(keys) + 2
        assert len(set(report.written_paths)) == len(report.written_paths)
        written: dict[str, bytes] = self._contents(directory)
        assert set(written) == {path.relative_to(directory).as_posix() for path in report.written_paths}
        assert len([name for name in written if name.startswith("annotated/") and name.endswith(".jpg")]) == len(keys)
        for name, content in sources.items():
            assert (tmp_path / name).read_bytes() == content

        _ = (directory / "notes.txt").write_text("mine", encoding="utf-8")
        repeated: ExportReport = self._export(keys, export_format, task, directory, is_annotated=True)
        assert repeated.written_paths == report.written_paths
        assert set(self._contents(directory)) == {*written, "notes.txt"}

    @pytest.mark.parametrize(
        ("export_format", "task", "expected"),
        [
            (ExportFormat.YOLO, RecognitionTask.DETECTION, {"0001.txt", "0001_2.txt"}),
            (ExportFormat.PASCAL_VOC, RecognitionTask.DETECTION, {"0001.xml", "0001_2.xml"}),
            (ExportFormat.LABELME, RecognitionTask.DETECTION, {"0001.json", "0001_2.json"}),
            (ExportFormat.YOLO_SEGMENTATION, RecognitionTask.SEGMENTATION, {"0001.txt", "0001_2.txt"}),
            (ExportFormat.LABELME_SEGMENTATION, RecognitionTask.SEGMENTATION, {"0001.json", "0001_2.json"}),
            (
                ExportFormat.MASK_PNG,
                RecognitionTask.SEGMENTATION,
                {"masks/0001_classes.png", "masks/0001_2_classes.png"},
            ),
            (ExportFormat.CLASS_FOLDERS, RecognitionTask.CLASSIFICATION, {"車/0001.jpg", "車/0001_2.jpg"}),
            (ExportFormat.HUGGING_FACE, RecognitionTask.CLASSIFICATION, {"0001.jpg", "0001_2.jpg"}),
        ],
    )
    def test_second_picture_of_a_name_is_numbered(
        self, export_format: ExportFormat, task: RecognitionTask, expected: set[str], tmp_path: Path
    ) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / name / "0001.jpg")) for name in ("cam1", "cam2")]
        _ = self._export(keys, export_format, task, tmp_path / "out")
        assert expected <= set(self._contents(tmp_path / "out"))

    @pytest.mark.parametrize("export_format", list(ExportFormat))
    def test_cancel_stops_the_labels_and_removes_what_was_written(
        self, export_format: ExportFormat, tmp_path: Path
    ) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / f"{index}.jpg")) for index in range(3)]
        task: RecognitionTask = sorted(export_format.tasks, key=str)[-1]
        cancelled_count: int = 0
        for allowed_count in range(1000):
            progress: CountedCancelProgress = CountedCancelProgress("Writing labels", allowed_count)
            output: Path = tmp_path / f"out{allowed_count}"
            try:
                _ = self._export(keys, export_format, task, output, progress=progress)
            except ExportCancelled as cancelled:
                cancelled_count += 1
                assert cancelled.replaced_count == 0
                assert not output.exists()
            else:
                assert not progress.is_cancelled
                break
        # The start of the stage, every picture and the end of the export.
        assert cancelled_count >= len(keys) + 1

    @pytest.mark.parametrize("export_format", list(ExportFormat))
    def test_failed_export_removes_its_files_and_keeps_the_file_it_could_not_replace(
        self, export_format: ExportFormat, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / f"{index}.jpg")) for index in range(3)]
        task: RecognitionTask = sorted(export_format.tasks, key=str)[-1]
        complete: Path = tmp_path / "complete"
        written: tuple[Path, ...] = self._export(keys, export_format, task, complete, is_annotated=True).written_paths
        replace: Callable[[Path, Path], Path] = Path.replace
        for number, failing in enumerate((written[0], written[len(written) // 2], written[-1])):
            relative: Path = failing.relative_to(complete)
            output: Path = tmp_path / f"out{number}"
            earlier: Path = output / relative
            earlier.parent.mkdir(parents=True)
            _ = earlier.write_bytes(b"earlier export")

            def replace_unless_full(source: Path, target: Path, failing: Path = earlier) -> Path:
                if Path(target) == Path(os.path.realpath(failing)):
                    raise OSError(errno.ENOSPC, "No space left on device", str(source))
                return replace(source, target)

            with monkeypatch.context() as patched:
                patched.setattr(Path, "replace", replace_unless_full)
                with pytest.raises(ExportFailed, match="No space left on device") as failed:
                    _ = self._export(keys, export_format, task, output, is_annotated=True)
            assert str(earlier) in str(failed.value)
            assert failed.value.replaced_count == 0
            assert self._contents(output) == {relative.as_posix(): b"earlier export"}

    def test_missing_drive_is_reported(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(Path, "exists", lambda path: False)
        with pytest.raises(FileNotFoundError):
            ExportTargets([]).make_directory(tmp_path / "out")

    def test_tables_tell_excel_their_encoding(self, tmp_path: Path) -> None:
        key: FrameKey = FrameKey(self._image(tmp_path / "a.jpg"))
        for export_format in (ExportFormat.CSV, ExportFormat.CROPPED_OBJECTS):
            for name, content in self._contents(self._exported(key, export_format, tmp_path / "out")).items():
                if name.endswith(".csv"):
                    assert content.startswith(b"\xef\xbb\xbf")
                    assert "車" in content.decode("utf-8-sig")

    def _exported(self, key: FrameKey, export_format: ExportFormat, directory: Path) -> Path:
        _ = self._export([key], export_format, DETECTION, directory)
        return directory

    def test_symbolic_link_stays_while_its_file_is_replaced(self, tmp_path: Path) -> None:
        output: Path = tmp_path / "out"
        output.mkdir()
        shared: Path = tmp_path / "shared.csv"
        _ = shared.write_text("earlier", "utf-8")
        link: Path = output / "results.csv"
        try:
            link.symlink_to(shared)
        except OSError:
            pytest.skip("links need a privilege here")
        key: FrameKey = FrameKey(self._image(tmp_path / "a.jpg"))
        _ = self._export([key], ExportFormat.CSV, RecognitionTask.DETECTION, output)
        assert link.is_symlink()
        assert "a.jpg" in shared.read_text("utf-8")

    @pytest.mark.parametrize("export_format", [ExportFormat.COCO, ExportFormat.CREATE_ML])
    def test_file_linked_from_another_disk_is_replaced(
        self, export_format: ExportFormat, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        output: Path = tmp_path / "out"
        key: FrameKey = FrameKey(self._image(tmp_path / "a.jpg"))
        [name] = [path.name for path in self._export([key], export_format, DETECTION, tmp_path / "x").written_paths]
        disk: Path = tmp_path / "disk"
        disk.mkdir()
        output.mkdir()
        try:
            (output / name).symlink_to(disk / name)
        except OSError:
            pytest.skip("links need a privilege here")
        rename: Callable[[str, str], None] = os.rename

        def rename_on_one_disk(source: str, target: str) -> None:
            if (disk in Path(source).parents) is not (disk in Path(target).parents):
                raise OSError(errno.EXDEV, "Cross-device link", str(source))
            rename(source, target)

        monkeypatch.setattr(os, "rename", rename_on_one_disk)
        _ = self._export([key], export_format, DETECTION, output)
        assert "a.jpg" in (disk / name).read_text("utf-8")
        assert [path.name for path in disk.iterdir()] == [name]

    def test_picture_larger_than_jpeg_allows_is_annotated_as_png(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(AnnotatedImageWriter, "JPEG_MAXIMUM_SIDE", WIDTH - 1)
        key: FrameKey = FrameKey(self._image(tmp_path / "a.jpg"))
        _ = self._export([key], ExportFormat.CSV, DETECTION, tmp_path / "out", is_annotated=True)
        with Image.open(tmp_path / "out" / "annotated" / "a.png") as picture:
            assert (picture.format, picture.size) == ("PNG", (WIDTH, HEIGHT))

    def test_annotated_video_cut_off_by_a_full_disk_is_reported(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        release: Callable[[OpenCVVideoWriter], None] = OpenCVVideoWriter.release

        def release_cut_off(writer: OpenCVVideoWriter) -> None:
            release(writer)
            path: Path = Path(writer.output_path)
            _ = path.write_bytes(path.read_bytes()[:100])

        monkeypatch.setattr(OpenCVVideoWriter, "release", release_cut_off)
        key: FrameKey = FrameKey(self._video(tmp_path / "clip.mp4"), 0)
        with pytest.raises(ExportFailed, match=r"clip\.mp4 could not be written completely"):
            _ = self._export([key], ExportFormat.CSV, RecognitionTask.DETECTION, tmp_path / "out", is_annotated=True)
        assert not (tmp_path / "out").exists()

    def test_names_avoid_every_other_picture(self) -> None:
        keys: list[FrameKey] = [
            FrameKey(Path("a/x.jpg")),
            FrameKey(Path("b/X.jpg")),
            FrameKey(Path("c/x_2.jpg")),
            FrameKey(Path("d/clip.mp4"), 1),
            FrameKey(Path("e/clip_f000001.jpg")),
        ]
        names: PictureNames = PictureNames(keys)
        assert [names.name_of(key) for key in keys] == ["x", "X_3", "x_2", "clip_f000001", "clip_f000001_2"]

    def test_yolo_class_names_are_utf_8(self, tmp_path: Path) -> None:
        key: FrameKey = FrameKey(self._image(tmp_path / "a.jpg"))
        _ = self._export([key], ExportFormat.YOLO, RecognitionTask.DETECTION, tmp_path / "out")
        assert (tmp_path / "out" / "classes.txt").read_bytes() == "車\ndog\n".encode()

    def test_yolo_labels_never_replace_the_class_list(self, tmp_path: Path) -> None:
        key: FrameKey = FrameKey(self._image(tmp_path / "Classes.jpg"))
        _ = self._export([key], ExportFormat.YOLO, RecognitionTask.DETECTION, tmp_path / "out")
        assert (tmp_path / "out" / "classes.txt").read_bytes() == "車\ndog\n".encode()
        assert "Classes_2.txt" in set(self._contents(tmp_path / "out"))

    def test_no_picture_is_named_like_the_class_list(self) -> None:
        keys: list[FrameKey] = [FrameKey(Path("a/classes.jpg")), FrameKey(Path("b/classes_2.png"))]
        names: PictureNames = PictureNames(keys)
        assert [names.name_of(key) for key in keys] == ["classes_3", "classes_2"]

    @pytest.mark.parametrize(
        ("export_format", "task"),
        [
            (ExportFormat.CLASS_FOLDERS, RecognitionTask.CLASSIFICATION),
            (ExportFormat.HUGGING_FACE, RecognitionTask.CLASSIFICATION),
            (ExportFormat.CROPPED_OBJECTS, RecognitionTask.DETECTION),
        ],
    )
    def test_missing_pictures_are_reported(
        self, export_format: ExportFormat, task: RecognitionTask, tmp_path: Path
    ) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / "a.jpg")), FrameKey(tmp_path / "gone.jpg")]
        report: ExportReport = self._export(keys, export_format, task, tmp_path / "out")
        assert (report.picture_count, report.skipped_count) == (1, 1)

    def test_pictures_missing_from_the_annotated_images_only_are_reported(self, tmp_path: Path) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / "a.jpg")), FrameKey(tmp_path / "gone.jpg")]
        report: ExportReport = self._export(
            keys, ExportFormat.CSV, RecognitionTask.DETECTION, tmp_path / "out", is_annotated=True
        )
        assert (report.picture_count, report.skipped_count, report.annotated_count) == (2, 1, 1)

    def test_sources_below_the_output_are_kept(self, tmp_path: Path) -> None:
        source: Path = self._image(tmp_path / "annotated" / "a.jpg")
        content: bytes = source.read_bytes()
        report: ExportReport = self._export(
            [FrameKey(source)], ExportFormat.CSV, RecognitionTask.DETECTION, tmp_path, is_annotated=True
        )
        assert source.read_bytes() == content
        assert tmp_path / "annotated" / "a_2.jpg" in report.written_paths

    def test_preview_names_pictures_as_the_export_does(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / name / "0001.jpg")) for name in ("cam1", "cam2")]
        preview: LabelPreview = self._preview(keys, ExportFormat.YOLO, keys[1])
        assert preview.file_name == "0001_2.txt"

        def refuse(*_: object) -> None:
            raise AssertionError("the preview wrote picture files")

        monkeypatch.setattr(PictureFiles, "prepare", refuse)
        document: object = json.loads(self._preview(keys, ExportFormat.COCO, None).text)
        assert isinstance(document, dict)
        assert len(document["images"]) == 2

    def test_preview_of_many_pictures_shows_the_first(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(LabelPreviewer, "MAXIMUM_PICTURES", 1)
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / name)) for name in ("a.jpg", "b.jpg")]
        preview: LabelPreview = self._preview(keys, ExportFormat.COCO, None)
        assert preview.is_truncated
        assert "b.jpg" not in preview.text

    def test_preview_refers_to_pictures_as_the_export_does(self, tmp_path: Path) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / "a.jpg"))]
        output: Path = tmp_path / "out"
        table: str = self._preview(
            keys, ExportFormat.CLASS_COLUMNS_CSV, None, output, RecognitionTask.CLASSIFICATION
        ).text
        assert table.splitlines()[1].startswith("../a.jpg,")
        document: object = json.loads(self._preview(keys, ExportFormat.LABELME, None, output).text)
        assert isinstance(document, dict)
        assert document["imagePath"] == "../a.jpg"
        assert not output.exists()

    def test_preview_numbers_the_classes_of_every_exported_picture(self, tmp_path: Path) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / name)) for name in ("a.jpg", "b.jpg")]
        media: dict[Path, MediaItem] = {key.path: MediaItem.image(key.path) for key in keys}
        items: list[ExportItem] = [self._item(key, RecognitionTask.DETECTION) for key in keys]
        first: RecognizedInstance = items[0].result.instances[0]
        items[0] = replace(
            items[0], result=replace(items[0].result, instances=(replace(first, class_name="renamed earlier"),))
        )
        items[1] = replace(items[1], result=replace(items[1].result, instances=(replace(first, class_name="gone"),)))
        preview: LabelPreview = LabelPreviewer(media).preview(
            items,
            RecognitionTask.DETECTION,
            keys[1],
            ExportFormat.YOLO,
            False,
            CropOptions(),
            CLASS_NAMES,
            tmp_path / "out",
        )
        assert preview.text.split()[0] == str(len(CLASS_NAMES) + 1)

    @classmethod
    def _preview(
        cls,
        keys: Sequence[FrameKey],
        export_format: ExportFormat,
        shown: FrameKey | None,
        output: Path = Path("/exports/new"),
        task: RecognitionTask = RecognitionTask.DETECTION,
    ) -> LabelPreview:
        media: dict[Path, MediaItem] = {key.path: MediaItem.image(key.path) for key in keys}
        return LabelPreviewer(media).preview(
            [cls._item(key, task) for key in keys], task, shown, export_format, True, CropOptions(), CLASS_NAMES, output
        )
