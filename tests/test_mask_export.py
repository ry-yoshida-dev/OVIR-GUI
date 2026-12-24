import json
import tracemalloc
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from segmentation_format import MaskPolygonizer, Polygon

from ovir_gui.data_types import ImageSize
from ovir_gui.export import ExportFormat, ExportItem, ExportOptions, ResultExporter
from ovir_gui.export.overlay_renderer import OverlayRenderer
from ovir_gui.export.writers.cropped_mask_polygonizer import CroppedMaskPolygonizer
from ovir_gui.media import FrameKey, MediaItem
from ovir_gui.results import FrameResult, InstanceMask, PixelBox, RecognitionTask, RecognizedInstance

WIDTH = 60
HEIGHT = 40
CLASS_NAMES = ("cat", "dog")


class TestMaskExport:
    """Masks are exported one instance at a time, with the ids, outlines and colors of the whole picture."""

    @staticmethod
    def _instance(name: str, confidence: float, *areas: tuple[int, int, int, int]) -> RecognizedInstance:
        dense: np.ndarray = np.zeros((HEIGHT, WIDTH), dtype=np.bool_)
        for left, top, right, bottom in areas:
            dense[top:bottom, left:right] = True
        mask: InstanceMask | None = InstanceMask.from_dense(dense)
        assert mask is not None
        return RecognizedInstance(name, name, confidence, mask.box, mask)

    @classmethod
    def _result(cls) -> FrameResult:
        return FrameResult(
            task=RecognitionTask.SEGMENTATION,
            image_size=ImageSize(WIDTH, HEIGHT),
            instances=(
                cls._instance("cat", 0.9, (4, 6, 14, 12)),
                cls._instance("dog", 0.8, (20, 10, 30, 20), (40, 30, 60, 40)),
            ),
        )

    @classmethod
    def _export(cls, tmp_path: Path, export_format: ExportFormat) -> Path:
        path: Path = tmp_path / "picture.png"
        Image.new("RGB", (WIDTH, HEIGHT), (40, 80, 120)).save(path)
        item: ExportItem = ExportItem(frame_key=FrameKey(path), result=cls._result(), labels=(), seconds=None)
        directory: Path = tmp_path / "out"
        _ = ResultExporter({path: MediaItem.image(path)}, {}, True).write(
            [item],
            RecognitionTask.SEGMENTATION,
            ExportOptions(export_format=export_format, output_directory=directory),
            CLASS_NAMES,
        )
        return directory

    def test_coco_annotations_are_numbered_through(self, tmp_path: Path) -> None:
        document = json.loads((self._export(tmp_path, ExportFormat.COCO_SEGMENTATION) / "annotations.json").read_text())
        assert [image["file_name"] for image in document["images"]] == ["picture.png"]
        assert [
            (entry["id"], entry["image_id"], entry["category_id"], entry["bbox"], entry["area"])
            for entry in document["annotations"]
        ] == [(1, 1, 1, [4.0, 6.0, 10.0, 6.0], 60.0), (2, 1, 2, [20.0, 10.0, 40.0, 30.0], 300.0)]
        assert [len(entry["segmentation"]) for entry in document["annotations"]] == [1, 2]

    def test_yolo_writes_a_line_for_every_instance(self, tmp_path: Path) -> None:
        directory: Path = self._export(tmp_path, ExportFormat.YOLO_SEGMENTATION)
        lines: list[str] = (directory / "picture.txt").read_text("utf-8").splitlines()
        assert [line.split()[0] for line in lines] == ["0", "1"]
        assert (directory / "classes.txt").read_text("utf-8") == "cat\ndog\n"

    def test_labelme_groups_the_regions_of_an_instance(self, tmp_path: Path) -> None:
        document = json.loads((self._export(tmp_path, ExportFormat.LABELME_SEGMENTATION) / "picture.json").read_text())
        assert [(shape["label"], shape["group_id"]) for shape in document["shapes"]] == [
            ("cat", None),
            ("dog", 1),
            ("dog", 1),
        ]
        assert (document["imageWidth"], document["imageHeight"]) == (WIDTH, HEIGHT)

    def test_outlines_match_those_traced_on_the_whole_picture(self) -> None:
        random: np.random.Generator = np.random.default_rng(3)
        masks: list[np.ndarray] = [random.random((HEIGHT, WIDTH)) < share for share in (0.02, 0.3, 0.7, 1.0)]
        corner: np.ndarray = np.zeros((HEIGHT, WIDTH), dtype=np.bool_)
        corner[-3:, -5:] = True
        for mask in [*masks, corner, np.zeros((HEIGHT, WIDTH), dtype=np.bool_)]:
            whole: tuple[Polygon, ...] = MaskPolygonizer().polygons(mask)
            cropped: tuple[Polygon, ...] = CroppedMaskPolygonizer().polygons(mask)
            assert [polygon.to_flat_list() for polygon in cropped] == [polygon.to_flat_list() for polygon in whole]

    def test_masks_are_tinted_in_order_of_confidence(self) -> None:
        picture: Image.Image = Image.new("RGB", (WIDTH, HEIGHT), (100, 100, 100))
        result: FrameResult = FrameResult(
            task=RecognitionTask.SEGMENTATION,
            image_size=ImageSize(WIDTH, HEIGHT),
            instances=(self._instance("cat", 0.9, (0, 0, 40, 40)), self._instance("dog", 0.5, (20, 0, 60, 40))),
        )
        pixels: np.ndarray = np.asarray(OverlayRenderer({"cat": "#ff0000", "dog": "#0000ff"}).render(picture, result))
        assert pixels[30, 10].tolist() == [170, 55, 55]
        assert pixels[30, 50].tolist() == [55, 55, 170]
        assert pixels[30, 30].tolist() == [145, 30, 94]
        assert np.asarray(picture).max() == 100

    def test_a_mask_reaching_beyond_the_picture_is_cut_off(self) -> None:
        mask: InstanceMask = InstanceMask(
            left=2, top=1, width=4, height=4, packed_bits=np.packbits(np.ones(16, dtype=np.uint8)), area=16
        )
        area, region = mask.region_in(4, 3)
        assert (area, region.shape) == ((slice(1, 3), slice(2, 4)), (2, 2))
        assert mask.dense(4, 3).sum() == 4
        assert not mask.dense(1, 1).any()

    @pytest.mark.parametrize(
        "export_format",
        [ExportFormat.COCO_SEGMENTATION, ExportFormat.YOLO_SEGMENTATION, ExportFormat.LABELME_SEGMENTATION],
    )
    def test_many_instances_take_no_more_memory_than_a_few_masks(
        self, export_format: ExportFormat, tmp_path: Path
    ) -> None:
        side: int = 1000
        count: int = 60
        path: Path = tmp_path / "large.png"
        Image.new("RGB", (side, side)).save(path)
        dense: np.ndarray = np.zeros((side, side), dtype=np.bool_)
        dense[100:140, 200:260] = True
        mask: InstanceMask | None = InstanceMask.from_dense(dense)
        instance: RecognizedInstance = RecognizedInstance("cat", "cat", 0.9, PixelBox(200, 100, 260, 140), mask)
        result: FrameResult = FrameResult(
            task=RecognitionTask.SEGMENTATION, image_size=ImageSize(side, side), instances=(instance,) * count
        )
        exporter: ResultExporter = ResultExporter({path: MediaItem.image(path)}, {}, True)
        item: ExportItem = ExportItem(frame_key=FrameKey(path), result=result, labels=(), seconds=None)
        options: ExportOptions = ExportOptions(export_format=export_format, output_directory=tmp_path / "out")
        tracemalloc.start()
        try:
            _ = exporter.write([item], RecognitionTask.SEGMENTATION, options, CLASS_NAMES)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert peak < 10 * side * side
