import csv
from collections.abc import Sequence
from pathlib import Path

from classification_format import (
    AnnotationDataset,
    AnnotationFormat,
    AnnotationWriter,
    CsvLayout,
    CsvWriter,
    ImageAnnotation,
    LabelAnnotation,
    LabelPresence,
)

from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem
from ..pictures.targets import ExportTargets
from ..progress import ExportProgress
from .cancellable_hugging_face import CancellableHuggingFaceWriter


class LabelAnnotationWriter:
    """
    Writes the classes of exported classifications in a classification format of ``classification_format``.

    Every scored class of a picture is labeled: present when it is exported, absent otherwise. Scores are kept as
    confidences when they are included.
    """

    def __init__(
        self,
        annotation_format: AnnotationFormat,
        csv_layout: CsvLayout | None,
        is_confidence_included: bool,
        progress: ExportProgress | None = None,
    ) -> None:
        """
        Write one classification format.

        Parameters
        ----------
        annotation_format : AnnotationFormat
            Classification format.
        csv_layout : CsvLayout | None
            Column layout of a CSV table; ``None`` for the other formats.
        is_confidence_included : bool
            Whether scores are written where the format allows.
        progress : ExportProgress | None, optional
            Progress of the export, stopping it once cancelled; ``None`` follows nothing.

        Raises
        ------
        ValueError
            If a CSV table has no column layout.
        """
        if annotation_format is AnnotationFormat.CSV and csv_layout is None:
            raise ValueError("a classification CSV table needs a column layout.")
        self._annotation_format: AnnotationFormat = annotation_format
        self._csv_layout: CsvLayout | None = csv_layout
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
            If the format cannot hold a name, or a written image would replace a source.
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        annotations: list[ImageAnnotation] = []
        for item in items:
            self._progress.check()
            picture_path: Path | None = pictures.path_of(item.frame_key)
            if picture_path is None:
                continue
            exported_class_names: frozenset[str] = frozenset(item.labels)
            annotations.append(
                ImageAnnotation(
                    image_path=picture_path,
                    labels=tuple(
                        LabelAnnotation(
                            class_name=score.class_name,
                            presence=(
                                LabelPresence.PRESENT
                                if score.class_name in exported_class_names
                                else LabelPresence.ABSENT
                            ),
                            confidence=score.score if self._is_confidence_included else None,
                        )
                        for score in item.result.class_scores
                    ),
                )
            )
        dataset: AnnotationDataset = AnnotationDataset.from_images(annotations, class_names=class_names)
        match self._annotation_format:
            case AnnotationFormat.CSV if self._csv_layout is not None:
                return self._write_table(CsvWriter(self._csv_layout), dataset, pictures.targets, directory)
            case AnnotationFormat.HUGGING_FACE:
                return CancellableHuggingFaceWriter(
                    self._is_confidence_included, pictures.targets, self._progress
                ).write(dataset, directory)
            case _:
                writer: AnnotationWriter = self._annotation_format.create_writer()
                return pictures.targets.write_together(directory, lambda folder: writer.write(dataset, folder))

    @staticmethod
    def _write_table(
        writer: CsvWriter, dataset: AnnotationDataset, targets: ExportTargets, directory: Path
    ) -> tuple[Path, ...]:
        # The table refers to the pictures relative to its directory, so its rows are built for the final one.
        rows: list[list[str]] = writer.build_rows(dataset, directory)
        target: Path = directory / writer.file_name
        with targets.writing(target) as partial, partial.open("w", encoding="utf-8", newline="") as table_file:
            csv.writer(table_file, lineterminator="\n").writerows(rows)
        return (target,)
