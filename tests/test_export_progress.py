import itertools
import json
import os
from collections.abc import Sequence
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from ovir_gui.data_types import ImageSize
from ovir_gui.export import (
    ExportCancelled,
    ExportFormat,
    ExportItem,
    ExportOptions,
    ExportProgress,
    ExportReport,
    ExportStep,
    ResultExporter,
)
from ovir_gui.media import FrameKey, MediaItem
from ovir_gui.results import FrameResult, PixelBox, RecognitionTask, RecognizedInstance

WIDTH: int = 32
HEIGHT: int = 24
FRAME_COUNT: int = 3


class TestExportProgress:
    """
    An export tells every stage with its count, and a cancelled one removes only the files it created.
    """

    @staticmethod
    def _image(path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (WIDTH, HEIGHT), (40, 80, 120)).save(path)
        return path

    @staticmethod
    def _video(path: Path) -> Path:
        writer: cv2.VideoWriter = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (WIDTH, HEIGHT))
        for index in range(FRAME_COUNT):
            writer.write(np.full((HEIGHT, WIDTH, 3), index * 60, dtype=np.uint8))
        writer.release()
        return path

    @staticmethod
    def _export(
        keys: Sequence[FrameKey],
        export_format: ExportFormat,
        directory: Path,
        progress: ExportProgress,
        is_annotated: bool = True,
    ) -> ExportReport:
        media: dict[Path, MediaItem] = {
            key.path: MediaItem.open(key.path) if key.frame_index is not None else MediaItem.image(key.path)
            for key in keys
        }
        instance: RecognizedInstance = RecognizedInstance("car", "car", 0.8, PixelBox(6.0, 4.0, 20.0, 16.0), None)
        items: list[ExportItem] = [
            ExportItem(
                frame_key=key,
                result=FrameResult(
                    task=RecognitionTask.DETECTION, image_size=ImageSize(WIDTH, HEIGHT), instances=(instance,)
                ),
                labels=(),
                seconds=None,
            )
            for key in keys
        ]
        options: ExportOptions = ExportOptions(
            export_format=export_format,
            output_directory=directory,
            is_annotated_image_saved=is_annotated,
            is_annotated_video_saved=is_annotated and any(key.frame_index is not None for key in keys),
        )
        return ResultExporter(media, {"car": "#ff0000"}, True).write(
            items, RecognitionTask.DETECTION, options, ("car",), progress
        )

    @staticmethod
    def _files(directory: Path) -> set[str]:
        return {path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file()}

    def test_every_stage_is_told_up_to_its_last_picture(self, tmp_path: Path) -> None:
        steps: list[ExportStep] = []
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / name)) for name in ("a.jpg", "b.jpg")]
        clock: itertools.count[int] = itertools.count()
        progress: ExportProgress = ExportProgress(steps.append, clock=lambda: float(next(clock)))
        _ = self._export(keys, ExportFormat.CSV, tmp_path / "out", progress)
        assert steps == [
            ExportStep("Writing labels", None, None),
            ExportStep("Drawing", 0, 2),
            ExportStep("Drawing", 1, 2),
            ExportStep("Drawing", 2, 2),
        ]

    def test_frames_are_counted_while_copied_and_drawn(self, tmp_path: Path) -> None:
        steps: list[ExportStep] = []
        video: Path = self._video(tmp_path / "clip.mp4")
        keys: list[FrameKey] = [FrameKey(video, 0), FrameKey(video, 2)]
        _ = self._export(keys, ExportFormat.COCO, tmp_path / "out", ExportProgress(steps.append))
        last_of: dict[str, ExportStep] = {step.title: step for step in steps}
        assert list(last_of) == ["Copying", "Writing labels", "Drawing", "Drawing frame"]
        assert last_of["Copying"] == ExportStep("Copying", 2, 2)
        assert last_of["Drawing frame"] == ExportStep("Drawing frame", FRAME_COUNT, FRAME_COUNT)

    def test_reports_are_spaced_apart_within_a_stage(self, tmp_path: Path) -> None:
        steps: list[ExportStep] = []
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / f"{index}.jpg")) for index in range(4)]
        _ = self._export(keys, ExportFormat.CSV, tmp_path / "out", ExportProgress(steps.append, clock=lambda: 0.0))
        assert [step for step in steps if step.title == "Drawing"] == [
            ExportStep("Drawing", 0, 4),
            ExportStep("Drawing", 4, 4),
        ]

    def test_cancel_removes_the_new_files_and_keeps_the_earlier_ones(self, tmp_path: Path) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / name)) for name in ("a.jpg", "b.jpg")]
        output: Path = tmp_path / "out"
        (output / "annotated").mkdir(parents=True)
        (output / "notes.txt").write_text("mine")
        earlier: Path = output / "annotated" / "a.jpg"
        earlier.write_bytes(b"earlier export")
        os.utime(earlier, ns=(0, 0))
        clock: itertools.count[int] = itertools.count()

        def cancel_after_first_drawing(step: ExportStep) -> None:
            if step == ExportStep("Drawing", 1, 2):
                progress.cancel()

        progress: ExportProgress = ExportProgress(cancel_after_first_drawing, clock=lambda: float(next(clock)))
        with pytest.raises(ExportCancelled) as cancelled:
            _ = self._export(keys, ExportFormat.CSV, output, progress)
        assert (cancelled.value.removed_count, cancelled.value.replaced_count) == (1, 1)
        assert self._files(output) == {"notes.txt", "annotated/a.jpg"}
        assert (output / "notes.txt").read_text() == "mine"

    def test_cancel_removes_the_folders_it_created(self, tmp_path: Path) -> None:
        video: Path = self._video(tmp_path / "clip.mp4")
        output: Path = tmp_path / "exports" / "new"

        def cancel_while_drawing(step: ExportStep) -> None:
            if step.title == "Drawing frame":
                progress.cancel()

        progress: ExportProgress = ExportProgress(cancel_while_drawing)
        with pytest.raises(ExportCancelled) as cancelled:
            _ = self._export([FrameKey(video, 0)], ExportFormat.COCO, output, progress)
        assert cancelled.value.replaced_count == 0
        assert cancelled.value.removed_count > 0
        assert not output.exists()
        assert (tmp_path / "exports").is_dir()

    def test_files_of_others_changing_meanwhile_do_not_matter(self, tmp_path: Path) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / name)) for name in ("a.jpg", "b.jpg")]
        output: Path = tmp_path / "out"
        output.mkdir()
        (output / "gone.txt").write_text("theirs")
        (output / "changed.txt").write_text("theirs")
        clock: itertools.count[int] = itertools.count()

        def cancel_after_first_drawing(step: ExportStep) -> None:
            if step == ExportStep("Drawing", 1, 2):
                (output / "gone.txt").unlink()
                os.utime(output / "changed.txt", ns=(0, 0))
                (output / "download.bin").write_text("theirs")
                progress.cancel()

        progress: ExportProgress = ExportProgress(cancel_after_first_drawing, clock=lambda: float(next(clock)))
        with pytest.raises(ExportCancelled) as cancelled:
            _ = self._export(keys, ExportFormat.CSV, output, progress)
        assert cancelled.value.replaced_count == 0
        assert self._files(output) == {"changed.txt", "download.bin"}

    def test_json_is_laid_out_as_one_document(self, tmp_path: Path) -> None:
        keys: list[FrameKey] = [FrameKey(self._image(tmp_path / name)) for name in ("a.jpg", "b.jpg")]
        _ = self._export(keys, ExportFormat.JSON, tmp_path / "out", ExportProgress(), is_annotated=False)
        text: str = (tmp_path / "out" / "results.json").read_text(encoding="utf-8")
        document: object = json.loads(text)
        assert isinstance(document, dict)
        assert list(document) == ["task", "classes", "pictures"]
        assert len(document["pictures"]) == 2
        assert text == json.dumps(document, ensure_ascii=False, indent=1)

    def test_cancelled_before_writing_leaves_nothing(self, tmp_path: Path) -> None:
        progress: ExportProgress = ExportProgress()
        progress.cancel()
        output: Path = tmp_path / "out"
        with pytest.raises(ExportCancelled) as cancelled:
            _ = self._export([FrameKey(self._image(tmp_path / "a.jpg"))], ExportFormat.CSV, output, progress)
        assert (cancelled.value.removed_count, cancelled.value.replaced_count) == (0, 0)
        assert not output.exists()
