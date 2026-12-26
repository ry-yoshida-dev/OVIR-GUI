from collections.abc import Sequence
from pathlib import Path

import numpy as np
from file_handler import FileHandler
from geometry import Box2D, Box2DFormat
from object_detection_format import (
    AnnotationDataset,
    AnnotationFormat,
    CocoWriter,
    CreateMlWriter,
    ImageAnnotation,
    ImageSize,
    LabelMeWriter,
    ObjectAnnotation,
    PascalVocWriter,
    YoloWriter,
)

from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem
from ..pictures.targets import ExportTargets
from ..progress import ExportProgress


class BoxAnnotationWriter:
    """Writes the boxes of exported instances in a box format of ``object_detection_format``."""

    def __init__(
        self, annotation_format: AnnotationFormat, is_confidence_included: bool, progress: ExportProgress | None = None
    ) -> None:
        """
        Write one box format.

        Parameters
        ----------
        annotation_format : AnnotationFormat
            Box format.
        is_confidence_included : bool
            Whether confidences are written where the format allows.
        progress : ExportProgress | None, optional
            Progress of the export, stopping it once cancelled; ``None`` follows nothing.
        """
        self._annotation_format: AnnotationFormat = annotation_format
        self._is_confidence_included: bool = is_confidence_included
        self._progress: ExportProgress = progress or ExportProgress()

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
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        annotations: list[ImageAnnotation] = []
        for item in items:
            self._progress.check()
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
                coco: CocoWriter = CocoWriter(is_confidence_included=self._is_confidence_included)
                return pictures.targets.write_together(directory, lambda folder: coco.write(dataset, folder))
            case AnnotationFormat.YOLO:
                return self._write_yolo(dataset, pictures.targets, directory)
            case AnnotationFormat.LABELME:
                return self._write_per_picture(LabelMeWriter(), dataset, pictures.targets, directory)
            case AnnotationFormat.PASCAL_VOC:
                return self._write_per_picture(PascalVocWriter(), dataset, pictures.targets, directory)
            case AnnotationFormat.CREATEML:
                return pictures.targets.write_together(
                    directory, lambda folder: CreateMlWriter().write(dataset, folder)
                )

    def _write_per_picture(
        self,
        writer: LabelMeWriter | PascalVocWriter,
        dataset: AnnotationDataset,
        targets: ExportTargets,
        directory: Path,
    ) -> tuple[Path, ...]:
        written: list[Path] = []
        for image in dataset.images:
            self._progress.check()
            label_path: Path = writer.label_path(image, directory)
            with targets.writing(label_path) as partial:
                if isinstance(writer, LabelMeWriter):
                    # The document refers to the picture relative to its directory, so it is built for the final one.
                    FileHandler.save(writer.build_document(image, directory), str(partial))
                else:
                    writer.write_label(image, dataset, partial)
            written.append(label_path)
        return tuple(written)

    def _write_yolo(self, dataset: AnnotationDataset, targets: ExportTargets, directory: Path) -> tuple[Path, ...]:
        # YoloWriter.write uses the encoding of the system, which cannot hold every class name on Windows.
        writer: YoloWriter = YoloWriter(is_confidence_included=self._is_confidence_included)
        class_path: Path = directory / writer.class_file_name
        written: list[Path] = []
        for image in dataset.images:
            self._progress.check()
            label_path: Path = writer.label_path(image, directory)
            if label_path.name.casefold() == writer.class_file_name.casefold():
                raise ValueError(f"the labels of {image.image_path.name} would replace {writer.class_file_name}.")
            with targets.writing(label_path) as partial:
                self._write_lines(writer.build_lines(image, dataset), partial)
            written.append(label_path)
        with targets.writing(class_path) as partial:
            self._write_lines(dataset.class_names, partial)
        return (*written, class_path)

    @staticmethod
    def _write_lines(lines: Sequence[str], path: Path) -> None:
        path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8", newline="\n")
