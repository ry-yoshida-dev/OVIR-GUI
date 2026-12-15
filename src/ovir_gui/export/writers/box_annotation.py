from collections.abc import Sequence
from pathlib import Path

import numpy as np
from geometry import Box2D, Box2DFormat
from object_detection_format import (
    AnnotationDataset,
    AnnotationFormat,
    CocoWriter,
    ImageAnnotation,
    ImageSize,
    ObjectAnnotation,
    YoloWriter,
)

from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem


class BoxAnnotationWriter:
    """Writes the boxes of exported instances in a box format of ``object_detection_format``."""

    def __init__(self, annotation_format: AnnotationFormat, is_confidence_included: bool) -> None:
        """
        Write one box format.

        Parameters
        ----------
        annotation_format : AnnotationFormat
            Box format.
        is_confidence_included : bool
            Whether confidences are written where the format allows.
        """
        self._annotation_format: AnnotationFormat = annotation_format
        self._is_confidence_included: bool = is_confidence_included

    def write(
        self, items: Sequence[ExportItem], pictures: PictureFiles, class_names: Sequence[str], directory: Path
    ) -> tuple[Path, ...]:
        """
        Write the annotation files.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures.
        pictures : PictureFiles
            Image file of every picture.
        class_names : Sequence[str]
            Classes placed first in id order.
        directory : Path
            Output directory.

        Returns
        -------
        tuple[Path, ...]
            Written files.

        Raises
        ------
        ValueError
            If a picture is named like the class list YOLO writes.
        """
        annotations: list[ImageAnnotation] = []
        for item in items:
            picture_path: Path | None = pictures.path_of(item.frame_key)
            if picture_path is None:
                continue
            annotations.append(
                ImageAnnotation(
                    image_path=picture_path,
                    image_size=ImageSize(width=item.result.image_size.width, height=item.result.image_size.height),
                    objects=tuple(
                        ObjectAnnotation(
                            box=Box2D.register(
                                value=np.array(instance.box.xyxy, dtype=np.float64), box2d_format=Box2DFormat.XYXY
                            ),
                            class_name=instance.class_name,
                            confidence=instance.confidence,
                        )
                        for instance in item.result.instances
                    ),
                )
            )
        dataset: AnnotationDataset = AnnotationDataset.from_images(annotations, class_names=class_names)
        match self._annotation_format:
            case AnnotationFormat.COCO:
                return CocoWriter(is_confidence_included=self._is_confidence_included).write(dataset, directory)
            case AnnotationFormat.YOLO:
                return self._write_yolo(dataset, directory)
            case _:
                return self._annotation_format.create_writer().write(dataset, directory)

    def _write_yolo(self, dataset: AnnotationDataset, directory: Path) -> tuple[Path, ...]:
        # YoloWriter.write uses the encoding of the system, which cannot hold every class name on Windows.
        writer: YoloWriter = YoloWriter(is_confidence_included=self._is_confidence_included)
        class_path: Path = directory / writer.class_file_name
        written: list[Path] = []
        for image in dataset.images:
            label_path: Path = writer.label_path(image, directory)
            if label_path.name.casefold() == writer.class_file_name.casefold():
                raise ValueError(f"the labels of {image.image_path.name} would replace {writer.class_file_name}.")
            self._write_lines(writer.build_lines(image, dataset), label_path)
            written.append(label_path)
        self._write_lines(dataset.class_names, class_path)
        return (*written, class_path)

    @staticmethod
    def _write_lines(lines: Sequence[str], path: Path) -> None:
        path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8", newline="\n")
