import csv
import json
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from ...data_types import JsonValue
from ...results import RecognitionTask
from ..finding_cells import FindingCells
from ..pictures.item import ExportItem
from ..pictures.targets import ExportTargets
from ..progress import ExportProgress


class TableExportWriter:
    """
    Writes exported results as one CSV table or one JSON document.

    The CSV has a row per instance for detection and segmentation, and a row per picture with its labels, separated by
    ``LABEL_SEPARATOR`` and best first, and the score of every class for classification. The JSON lists every
    picture with its findings; segmentation instances carry their mask outlines as polygons.
    """

    CSV_NAME: ClassVar[str] = "results.csv"
    JSON_NAME: ClassVar[str] = "results.json"
    LABEL_SEPARATOR: ClassVar[str] = ";"

    def __init__(self, is_confidence_included: bool, progress: ExportProgress | None = None) -> None:
        """
        Write tables with or without confidences.

        Parameters
        ----------
        is_confidence_included : bool
            Whether confidences and scores are written.
        progress : ExportProgress | None, optional
            Progress of the export, stopping it once cancelled; ``None`` follows nothing.
        """
        self._is_confidence_included: bool = is_confidence_included
        self._progress: ExportProgress = progress or ExportProgress()

    def write_csv(
        self,
        items: Sequence[ExportItem],
        task: RecognitionTask,
        class_names: Sequence[str],
        targets: ExportTargets,
        directory: Path,
    ) -> Path:
        """
        Write the table.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures.
        task : RecognitionTask
            Task of the results.
        class_names : Sequence[str]
            Classes in column order for classification; classes only the results report follow.
        targets : ExportTargets
            Files of the export.
        directory : Path
            Output directory.

        Returns
        -------
        Path
            Written file.

        Raises
        ------
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        directory.mkdir(parents=True, exist_ok=True)
        rows: list[list[str]] = (
            self._label_rows(items, self._with_result_classes(items, class_names))
            if task is RecognitionTask.CLASSIFICATION
            else self._instance_rows(items)
        )
        target: Path = directory / self.CSV_NAME
        with targets.writing(target) as partial, partial.open("w", newline="", encoding="utf-8") as file:
            csv.writer(file).writerows(rows)
        return target

    def write_json(
        self,
        items: Sequence[ExportItem],
        task: RecognitionTask,
        class_names: Sequence[str],
        targets: ExportTargets,
        directory: Path,
    ) -> Path:
        """
        Write the document.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures.
        task : RecognitionTask
            Task of the results.
        class_names : Sequence[str]
            Classes in id order; classes only the results report follow.
        targets : ExportTargets
            Files of the export.
        directory : Path
            Output directory.

        Returns
        -------
        Path
            Written file.

        Raises
        ------
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        directory.mkdir(parents=True, exist_ok=True)
        classes: tuple[str, ...] = self._with_result_classes(items, class_names)
        pictures: list[JsonValue] = []
        for item in items:
            self._progress.check()
            entry: dict[str, JsonValue] = {
                "media": str(item.frame_key.path),
                "frame": item.frame_key.frame_index,
                "seconds": item.seconds,
                "width": item.result.image_size.width,
                "height": item.result.image_size.height,
            }
            if task is RecognitionTask.CLASSIFICATION:
                entry["labels"] = list[JsonValue](item.labels)
                if self._is_confidence_included:
                    entry["scores"] = {
                        score.class_name: {
                            "score": score.score,
                            "logit": score.logit,
                            "similarity": score.similarity,
                            "matched_prompt": score.matched_prompt,
                            "best_template": score.matched_template,
                        }
                        for score in item.result.class_scores
                    }
            else:
                instances: list[JsonValue] = []
                for instance in item.result.instances:
                    instance_entry: dict[str, JsonValue] = {
                        "class": instance.class_name,
                        "matched_prompt": instance.matched_prompt,
                        "box": list(instance.box.xyxy),
                    }
                    if self._is_confidence_included:
                        instance_entry["confidence"] = instance.confidence
                    if instance.mask is not None:
                        instance_entry["area"] = instance.mask.area
                        instance_entry["polygons"] = [
                            [coordinate for point in polygon for coordinate in point]
                            for polygon in instance.mask.polygons()
                        ]
                    instances.append(instance_entry)
                entry["instances"] = instances
            pictures.append(entry)
        document: dict[str, JsonValue] = {"task": task.value, "classes": list(classes), "pictures": pictures}
        target: Path = directory / self.JSON_NAME
        with targets.writing(target) as partial:
            partial.write_text(self._indented(document), encoding="utf-8")
        return target

    def _indented(self, document: dict[str, JsonValue]) -> str:
        # Indenting is the slow part of a large document, so it can be stopped as well.
        chunks: list[str] = []
        for chunk in json.JSONEncoder(ensure_ascii=False, indent=1).iterencode(document):
            self._progress.check()
            chunks.append(chunk)
        return "".join(chunks)

    def _label_rows(self, items: Sequence[ExportItem], class_names: Sequence[str]) -> list[list[str]]:
        header: list[str] = ["media", "frame", "seconds", "labels"]
        if self._is_confidence_included:
            header.extend(f"score:{name}" for name in class_names)
        rows: list[list[str]] = [header]
        for item in items:
            self._progress.check()
            row: list[str] = [
                *FindingCells.picture(item.frame_key, item.seconds),
                self.LABEL_SEPARATOR.join(item.labels),
            ]
            if self._is_confidence_included:
                scores: dict[str, float] = {score.class_name: score.score for score in item.result.class_scores}
                row.extend(f"{scores[name]:.6f}" if name in scores else "" for name in class_names)
            rows.append(row)
        return rows

    def _instance_rows(self, items: Sequence[ExportItem]) -> list[list[str]]:
        header: list[str] = ["media", "frame", "seconds", "class", "matched_prompt"]
        if self._is_confidence_included:
            header.append("confidence")
        header.extend(["x_min", "y_min", "x_max", "y_max", "area"])
        rows: list[list[str]] = [header]
        for item in items:
            self._progress.check()
            for index in range(len(item.result.instances)):
                cells: FindingCells = FindingCells(item.frame_key, item.seconds, item.result.finding_of(index))
                row: list[str] = list(cells.leading)
                if self._is_confidence_included:
                    row.append(cells.confidence)
                row.extend(cells.corners)
                row.append(cells.area)
                rows.append(row)
        return rows

    @staticmethod
    def _with_result_classes(items: Sequence[ExportItem], class_names: Sequence[str]) -> tuple[str, ...]:
        ordered: dict[str, None] = dict.fromkeys(class_names)
        for item in items:
            ordered.update(dict.fromkeys(item.result.class_names))
        return tuple(ordered)
