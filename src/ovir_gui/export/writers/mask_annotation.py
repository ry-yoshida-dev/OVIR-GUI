import json
from collections.abc import Iterator, Sequence
from dataclasses import replace
from pathlib import Path

from segmentation_format import (
    AnnotationDataset,
    AnnotationFormat,
    CocoWriter,
    ImageAnnotation,
    ImageSize,
    InstanceAnnotation,
    LabelMeWriter,
    YoloWriter,
)

from ...data_types import BoolArray, JsonValue
from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem
from ..pictures.targets import ExportTargets
from ..progress import ExportProgress
from .cropped_mask_polygonizer import CroppedMaskPolygonizer


class MaskAnnotationWriter:
    """
    Writes the masks of exported instances in a format of ``segmentation_format``.

    Full-resolution masks are built one instance at a time, so neither a long video nor a large picture with many
    instances holds more than one in memory. What the format's writer makes of the single instances is merged: COCO into
    one ``annotations.json`` with continuous ids, YOLO and LabelMe into one label file per picture.
    """

    def __init__(
        self, annotation_format: AnnotationFormat, is_confidence_included: bool, progress: ExportProgress | None = None
    ) -> None:
        """
        Write one mask format.

        Parameters
        ----------
        annotation_format : AnnotationFormat
            Mask format.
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
            Classes placed first in id order; classes only results report follow.
        directory : Path
            Output directory.

        Returns
        -------
        tuple[Path, ...]
            Written files.

        Raises
        ------
        ValueError
            If a picture is named like the class list YOLO writes, or the format holds no instances.
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        located: list[tuple[Path, ExportItem]] = []
        for item in items:
            picture_path: Path | None = pictures.path_of(item.frame_key)
            if picture_path is not None:
                located.append((picture_path, item))
        ordered_class_names: dict[str, None] = dict.fromkeys(class_names)
        for _, item in located:
            ordered_class_names.update(dict.fromkeys(instance.class_name for instance in item.result.instances))
        all_class_names: tuple[str, ...] = tuple(ordered_class_names)
        directory.mkdir(parents=True, exist_ok=True)
        match self._annotation_format:
            case AnnotationFormat.COCO:
                return self._write_coco(located, all_class_names, pictures.targets, directory)
            case AnnotationFormat.YOLO:
                return self._write_yolo(located, all_class_names, pictures.targets, directory)
            case AnnotationFormat.LABELME:
                return self._write_labelme(located, pictures.targets, directory)
            case AnnotationFormat.SEMANTIC_MASK:
                raise ValueError(f"{self._annotation_format.value} does not hold instances.")

    def _write_yolo(
        self,
        located: Sequence[tuple[Path, ExportItem]],
        class_names: tuple[str, ...],
        targets: ExportTargets,
        directory: Path,
    ) -> tuple[Path, ...]:
        writer: YoloWriter = YoloWriter(
            is_confidence_included=self._is_confidence_included, polygonizer=CroppedMaskPolygonizer()
        )
        class_path: Path = writer.class_list_file.path(directory)
        written: list[Path] = []
        for picture_path, item in located:
            self._progress.check()
            image: ImageAnnotation = self._image(picture_path, item)
            dataset: AnnotationDataset = AnnotationDataset(images=(image,), class_names=class_names)
            label_path: Path = writer.label_path(image, directory)
            if label_path.name.casefold() == class_path.name.casefold():
                raise ValueError(f"the labels of {picture_path.name} would replace {class_path.name}.")
            with (
                targets.writing(label_path) as partial,
                partial.open("w", encoding="utf-8", newline="\n") as label_file,
            ):
                for instance in self._instances(item):
                    single: ImageAnnotation = replace(image, instances=(instance,))
                    label_file.writelines(f"{line}\n" for line in writer.build_lines(single, dataset))
            written.append(label_path)
        class_paths: tuple[Path, ...] = targets.write_together(
            directory, lambda folder: (writer.class_list_file.write(class_names, folder),)
        )
        return (*written, *class_paths)

    def _write_labelme(
        self, located: Sequence[tuple[Path, ExportItem]], targets: ExportTargets, directory: Path
    ) -> tuple[Path, ...]:
        writer: LabelMeWriter = LabelMeWriter(polygonizer=CroppedMaskPolygonizer())
        written: dict[Path, None] = {}
        for picture_path, item in located:
            self._progress.check()
            image: ImageAnnotation = self._image(picture_path, item)
            document: dict[str, JsonValue] = writer.build_document(image, directory)
            shapes: list[JsonValue] = []
            for index, instance in enumerate(self._instances(item)):
                single: ImageAnnotation = replace(image, instances=(instance,))
                for shape in self._entries(writer.build_document(single, directory), "shapes"):
                    if shape["group_id"] is not None:
                        shape["group_id"] = index
                    shapes.append(shape)
            document["shapes"] = shapes
            target: Path = writer.label_path(image, directory)
            with targets.writing(target) as partial:
                partial.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
            written[target] = None
        return tuple(written)

    def _write_coco(
        self,
        located: Sequence[tuple[Path, ExportItem]],
        class_names: tuple[str, ...],
        targets: ExportTargets,
        directory: Path,
    ) -> tuple[Path, ...]:
        writer: CocoWriter = CocoWriter(
            is_confidence_included=self._is_confidence_included, polygonizer=CroppedMaskPolygonizer()
        )
        images: list[JsonValue] = []
        annotations: list[JsonValue] = []
        categories: JsonValue = writer.build_document(AnnotationDataset(images=(), class_names=class_names))[
            "categories"
        ]
        for picture_path, item in located:
            self._progress.check()
            picture: ImageAnnotation = self._image(picture_path, item)
            image_id: int = len(images) + 1
            document: dict[str, JsonValue] = writer.build_document(AnnotationDataset((picture,), class_names))
            for image in self._entries(document, "images"):
                image["id"] = image_id
                images.append(image)
            for instance in self._instances(item):
                single: AnnotationDataset = AnnotationDataset(
                    images=(replace(picture, instances=(instance,)),), class_names=class_names
                )
                for annotation in self._entries(writer.build_document(single), "annotations"):
                    annotation["id"] = len(annotations) + 1
                    annotation["image_id"] = image_id
                    annotations.append(annotation)
        merged: dict[str, JsonValue] = {"images": images, "annotations": annotations, "categories": categories}
        target: Path = directory / writer.file_name
        with targets.writing(target) as partial:
            partial.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
        return (target,)

    @staticmethod
    def _image(picture_path: Path, item: ExportItem) -> ImageAnnotation:
        size: ImageSize = ImageSize(width=item.result.image_size.width, height=item.result.image_size.height)
        return ImageAnnotation(image_path=picture_path, image_size=size)

    def _instances(self, item: ExportItem) -> Iterator[InstanceAnnotation]:
        """Instances with their full-resolution masks, each built only when it is asked for."""
        for instance in item.result.instances:
            self._progress.check()
            if instance.mask is None:
                continue
            mask: BoolArray = instance.mask.dense(item.result.image_size.width, item.result.image_size.height)
            if bool(mask.any()):
                yield InstanceAnnotation(mask=mask, class_name=instance.class_name, confidence=instance.confidence)

    @staticmethod
    def _entries(document: dict[str, JsonValue], key: str) -> list[dict[str, JsonValue]]:
        value: JsonValue = document[key]
        if not isinstance(value, list):
            raise TypeError(f"COCO {key} must be a list. got {type(value).__name__}")
        entries: list[dict[str, JsonValue]] = []
        for entry in value:
            if not isinstance(entry, dict):
                raise TypeError(f"COCO {key} entries must be objects. got {type(entry).__name__}")
            entries.append(entry)
        return entries
