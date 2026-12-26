import json
from pathlib import Path
from xml.etree import ElementTree

import pytest
from PIL import Image

from ovir_gui.data_types import ImageSize
from ovir_gui.export import ExportFormat, ExportItem, ExportOptions, ResultExporter
from ovir_gui.media import FrameKey, MediaItem
from ovir_gui.results import FrameResult, PixelBox, RecognitionTask, RecognizedInstance

SIZE: ImageSize = ImageSize(width=32, height=24)
CLASS_NAMES: tuple[str, ...] = ("dog", "car")


class TestBoxExport:
    """
    The training formats hold the corners, centers, sizes and class numbers worked out by hand for two boxes.
    """

    @pytest.fixture(autouse=True)
    def picture(self, tmp_path: Path) -> None:
        self.path: Path = tmp_path / "picture.png"
        Image.new("RGB", (SIZE.width, SIZE.height)).save(self.path)
        self.output: Path = tmp_path / "out"

    def _export(self, export_format: ExportFormat, is_confidence_included: bool = True) -> None:
        result: FrameResult = FrameResult(
            task=RecognitionTask.DETECTION,
            image_size=SIZE,
            instances=(
                RecognizedInstance("car", "car", 0.8, PixelBox(6.0, 4.0, 20.0, 16.0)),
                RecognizedInstance("dog", "dog", 0.5, PixelBox(0.0, 1.5, 32.0, 24.0)),
            ),
        )
        item: ExportItem = ExportItem(frame_key=FrameKey(self.path), result=result, labels=(), seconds=None)
        options: ExportOptions = ExportOptions(
            export_format=export_format, output_directory=self.output, is_confidence_included=is_confidence_included
        )
        _ = ResultExporter({self.path: MediaItem.image(self.path)}, {}, True).write(
            [item], RecognitionTask.DETECTION, options, CLASS_NAMES
        )

    @pytest.mark.parametrize("is_confidence_included", [True, False])
    def test_yolo(self, is_confidence_included: bool) -> None:
        self._export(ExportFormat.YOLO, is_confidence_included)
        car, dog = (
            [float(value) for value in line.split()]
            for line in (self.output / "picture.txt").read_text("utf-8").splitlines()
        )
        assert car == pytest.approx(
            [1, 13 / 32, 10 / 24, 14 / 32, 12 / 24, *([0.8] * is_confidence_included)], abs=1e-6
        )
        assert dog == pytest.approx(
            [0, 16 / 32, 12.75 / 24, 32 / 32, 22.5 / 24, *([0.5] * is_confidence_included)], abs=1e-6
        )
        assert (self.output / "classes.txt").read_text("utf-8") == "dog\ncar\n"

    def test_pascal_voc(self) -> None:
        self._export(ExportFormat.PASCAL_VOC)
        root: ElementTree.Element = ElementTree.parse(self.output / "picture.xml").getroot()
        assert [root.findtext(f"size/{name}") for name in ("width", "height", "depth")] == ["32", "24", "3"]
        assert root.findtext("filename") == "picture.png"
        assert [
            [found.findtext("name"), *(found.findtext(f"bndbox/{edge}") for edge in ("xmin", "ymin", "xmax", "ymax"))]
            for found in root.iter("object")
        ] == [["car", "6", "4", "20", "16"], ["dog", "0", "2", "32", "24"]]

    def test_labelme(self) -> None:
        self._export(ExportFormat.LABELME)
        document = json.loads((self.output / "picture.json").read_text("utf-8"))
        assert [(shape["label"], shape["shape_type"], shape["points"]) for shape in document["shapes"]] == [
            ("car", "rectangle", [[6.0, 4.0], [20.0, 16.0]]),
            ("dog", "rectangle", [[0.0, 1.5], [32.0, 24.0]]),
        ]
        assert (document["imageWidth"], document["imageHeight"]) == (32, 24)
        assert (self.output / document["imagePath"]).resolve() == self.path.resolve()

    def test_create_ml_places_boxes_by_their_center(self) -> None:
        self._export(ExportFormat.CREATE_ML)
        assert json.loads((self.output / "annotations.json").read_text("utf-8")) == [
            {
                "image": "picture.png",
                "annotations": [
                    {"label": "car", "coordinates": {"x": 13.0, "y": 10.0, "width": 14.0, "height": 12.0}},
                    {"label": "dog", "coordinates": {"x": 16.0, "y": 12.75, "width": 32.0, "height": 22.5}},
                ],
            }
        ]
