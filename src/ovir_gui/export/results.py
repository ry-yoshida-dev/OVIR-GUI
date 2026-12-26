import contextlib
import os
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from classification_format import AnnotationFormat as LabelAnnotationFormat
from object_detection_format import AnnotationFormat as BoxAnnotationFormat
from segmentation_format import AnnotationFormat as MaskAnnotationFormat

from ..media import FrameKey, MediaItem
from ..results import RecognitionTask
from .cancelled import ExportCancelled
from .choices.format import ExportFormat
from .failed import ExportFailed
from .options import ExportOptions
from .overlay_renderer import OverlayRenderer
from .pictures.files import PictureFiles
from .pictures.item import ExportItem
from .pictures.names import PictureNames
from .pictures.staged_output import StagedOutput
from .placed_copies import PlacedCopies
from .progress import ExportProgress
from .report import ExportReport
from .writers.annotated_image import AnnotatedImageWriter
from .writers.annotated_video import AnnotatedVideoWriter
from .writers.box_annotation import BoxAnnotationWriter
from .writers.class_folder import ClassFolderWriter
from .writers.cropped_object import CroppedObjectWriter
from .writers.label_annotation import LabelAnnotationWriter
from .writers.mask_annotation import MaskAnnotationWriter
from .writers.mask_image import MaskImageWriter
from .writers.table import TableExportWriter


class ResultExporter:
    """
    Writes exported pictures in the chosen format, with optional annotated images and videos.

    It runs off the owning thread and touches only what it is given.
    """

    def __init__(
        self, media: Mapping[Path, MediaItem], class_colors: Mapping[str, str], is_label_confidence_shown: bool
    ) -> None:
        """
        Export pictures of open media.

        Parameters
        ----------
        media : Mapping[Path, MediaItem]
            Open media, telling videos apart.
        class_colors : Mapping[str, str]
            ``#rrggbb`` color of every class for drawings.
        is_label_confidence_shown : bool
            Whether drawn labels carry the confidence.
        """
        self._media: dict[Path, MediaItem] = dict(media)
        self._renderer: OverlayRenderer = OverlayRenderer(class_colors, is_label_confidence_shown)

    def write(
        self,
        items: Sequence[ExportItem],
        task: RecognitionTask,
        options: ExportOptions,
        class_names: Sequence[str],
        progress: ExportProgress | None = None,
    ) -> ExportReport:
        """
        Export the pictures.

        A cancelled or failed export removes the files it created; files that were there before are kept, though those
        it had already replaced keep their new contents. Each is replaced only once the new one is complete. A finished
        export sorting pictures by class removes the copies earlier ones left of them in the folders of other classes.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures with their selected findings.
        task : RecognitionTask
            Task of the results.
        options : ExportOptions
            Format, destination and extras.
        class_names : Sequence[str]
            Current classes in id order.
        progress : ExportProgress | None
            Told every stage, picture and frame, and able to cancel the export; ``None`` follows nothing.

        Returns
        -------
        ExportReport
            Counts and written files.

        Raises
        ------
        ValueError
            If nothing is exported or the format does not fit the task.
        ExportFailed
            If a file cannot be written or anything else stops the export, with the files already replaced.
        ExportCancelled
            If the export was cancelled, with the files removed and the ones already replaced.
        """
        self._require_exportable(items, task, options)
        stage_progress: ExportProgress = progress or ExportProgress()
        pictures: PictureFiles = PictureFiles(
            self._media, PictureNames(item.frame_key for item in items), stage_progress
        )
        try:
            return self._write(items, task, options, class_names, stage_progress, pictures)
        except ExportCancelled:
            removed_count, replaced_count = pictures.targets.remove_created()
            raise ExportCancelled(removed_count, replaced_count) from None
        except Exception as error:
            failed: ExportFailed = ExportFailed(self._reason_of(error))
            # What stopped the export, such as a drive that is gone, may stop the cleaning as well.
            failed.replaced_count = pictures.targets.replaced_count
            with contextlib.suppress(OSError):
                _ = pictures.targets.remove_created()
            raise failed from error

    def _write(
        self,
        items: Sequence[ExportItem],
        task: RecognitionTask,
        options: ExportOptions,
        class_names: Sequence[str],
        progress: ExportProgress,
        pictures: PictureFiles,
    ) -> ExportReport:
        written: list[Path] = []
        directory: Path = options.output_directory
        export_format: ExportFormat = options.export_format
        # Only the output directory itself is removed again when the export stops, not the folders it is in.
        directory.parent.mkdir(parents=True, exist_ok=True)
        pictures.targets.make_directory(directory)
        frame_keys: list[FrameKey] = [item.frame_key for item in items]
        if export_format.is_picture_copied:
            with tempfile.TemporaryDirectory(prefix="ovir_export_") as temporary:
                pictures.prepare(frame_keys, export_format.picture_identity, Path(temporary))
                pictures.skip_missing()
                progress.begin("Writing labels", None)
                written.extend(self._write_format(items, task, options, class_names, pictures, progress))
        else:
            if export_format.is_picture_file_needed:
                pictures.prepare(frame_keys, export_format.picture_identity, directory)
            written.extend(pictures.written_paths)
            progress.begin("Writing labels", None)
            written.extend(self._write_format(items, task, options, class_names, pictures, progress))
        exported: list[ExportItem] = [item for item in items if item.frame_key not in pictures.skipped_keys]
        annotated_count: int | None = None
        if options.is_annotated_image_saved:
            progress.begin("Drawing", len({item.frame_key for item in items}))
            annotated_paths: tuple[Path, ...] = AnnotatedImageWriter(self._renderer).write(items, pictures, directory)
            written.extend(annotated_paths)
            annotated_count = len(annotated_paths)
        if options.is_annotated_video_saved:
            video_paths: tuple[Path, ...] = AnnotatedVideoWriter(self._renderer, progress).write(
                items, self._media, pictures, directory
            )
            written.extend(video_paths)
            annotated_count = (annotated_count or 0) + len(video_paths)
        # A cancel arriving while the last file was written must not end as a finished export.
        progress.check()
        outdated_counts: tuple[int, int] = (0, 0)
        if export_format in PlacedCopies.FORMATS:
            outdated_counts = PlacedCopies(directory, export_format).update(
                pictures.placed_paths, [item.frame_key for item in exported], pictures.targets
            )
        return ExportReport(
            format_name=export_format.label,
            output_directory=directory,
            picture_count=len(exported),
            skipped_count=len(pictures.skipped_keys),
            finding_count=sum(
                len(item.labels) if task is RecognitionTask.CLASSIFICATION else len(item.result.instances)
                for item in exported
            ),
            written_paths=tuple(written),
            annotated_count=annotated_count,
            outdated_removed_count=outdated_counts[0],
            outdated_kept_count=outdated_counts[1],
        )

    def write_labels(
        self,
        items: Sequence[ExportItem],
        task: RecognitionTask,
        options: ExportOptions,
        class_names: Sequence[str],
        names: PictureNames,
        staging_directory: Path,
    ) -> tuple[Path, ...]:
        """
        Write what an export of the pictures would into another directory, without the picture files its labels need.

        The labels refer to the pictures as those of the export do, and nothing is written to its output directory.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Pictures to write, all of the exported ones or some.
        task : RecognitionTask
            Task of the results.
        options : ExportOptions
            Format and destination; annotated media are not written.
        class_names : Sequence[str]
            Current classes in id order.
        names : PictureNames
            Names of all exported pictures.
        staging_directory : Path
            Existing directory receiving the files in place of the output directory.

        Returns
        -------
        tuple[Path, ...]
            Written files, named as the export names them in the output directory.

        Raises
        ------
        ValueError
            If there are no pictures or the format does not fit the task.
        OSError
            If a file cannot be written.
        """
        self._require_exportable(items, task, options)
        export_format: ExportFormat = options.export_format
        pictures: PictureFiles = PictureFiles(
            self._media, names, staging=StagedOutput(options.output_directory, staging_directory)
        )
        frame_keys: list[FrameKey] = [item.frame_key for item in items]
        if not export_format.is_picture_copied:
            pictures.plan(frame_keys, export_format.picture_identity, options.output_directory)
            return self._write_format(items, task, options, class_names, pictures, ExportProgress())
        with tempfile.TemporaryDirectory(prefix="ovir_export_", dir=staging_directory) as temporary:
            pictures.prepare(frame_keys, export_format.picture_identity, Path(temporary))
            pictures.skip_missing()
            return self._write_format(items, task, options, class_names, pictures, ExportProgress())

    @staticmethod
    def _reason_of(error: Exception) -> str:
        # The text of an OSError quotes its file as Python would, which doubles the backslashes of Windows paths.
        if isinstance(error, OSError) and error.strerror and error.filename is not None:
            return f"{error.strerror}: {os.fsdecode(error.filename)}"
        return str(error)

    @staticmethod
    def _require_exportable(items: Sequence[ExportItem], task: RecognitionTask, options: ExportOptions) -> None:
        if not items:
            raise ValueError("No recognized pictures to export.")
        if task not in options.export_format.tasks:
            raise ValueError(f"{options.export_format.label} cannot hold {task.value} results.")

    def _write_format(
        self,
        items: Sequence[ExportItem],
        task: RecognitionTask,
        options: ExportOptions,
        class_names: Sequence[str],
        pictures: PictureFiles,
        progress: ExportProgress,
    ) -> tuple[Path, ...]:
        directory: Path = options.output_directory
        is_confidence_included: bool = options.is_confidence_included
        match options.export_format:
            case ExportFormat.CSV:
                return (
                    TableExportWriter(is_confidence_included, progress).write_csv(
                        items, task, class_names, pictures.targets, directory
                    ),
                )
            case ExportFormat.JSON:
                return (
                    TableExportWriter(is_confidence_included, progress).write_json(
                        items, task, class_names, pictures.targets, directory
                    ),
                )
            case (
                ExportFormat.COCO
                | ExportFormat.YOLO
                | ExportFormat.PASCAL_VOC
                | ExportFormat.LABELME
                | ExportFormat.CREATE_ML
            ):
                box_format: BoxAnnotationFormat | None = options.export_format.box_annotation_format
                if box_format is None:
                    raise ValueError(f"{options.export_format.label} has no box writer.")
                return BoxAnnotationWriter(box_format, is_confidence_included, progress).write(
                    items, pictures, class_names, directory
                )
            case ExportFormat.COCO_SEGMENTATION | ExportFormat.YOLO_SEGMENTATION | ExportFormat.LABELME_SEGMENTATION:
                mask_format: MaskAnnotationFormat | None = options.export_format.mask_annotation_format
                if mask_format is None:
                    raise ValueError(f"{options.export_format.label} has no mask writer.")
                return MaskAnnotationWriter(mask_format, is_confidence_included, progress).write(
                    items, pictures, class_names, directory
                )
            case (
                ExportFormat.CLASS_COLUMNS_CSV
                | ExportFormat.LABEL_LIST_CSV
                | ExportFormat.HUGGING_FACE
                | ExportFormat.PASCAL_VOC_IMAGE_SETS
                | ExportFormat.OPEN_IMAGES
            ):
                label_format: LabelAnnotationFormat | None = options.export_format.label_annotation_format
                if label_format is None:
                    raise ValueError(f"{options.export_format.label} has no classification writer.")
                return LabelAnnotationWriter(
                    label_format, options.export_format.csv_layout, is_confidence_included, progress
                ).write(items, pictures, class_names, directory)
            case ExportFormat.MASK_PNG:
                return MaskImageWriter(progress).write(items, pictures, class_names, directory)
            case ExportFormat.CLASS_FOLDERS:
                return ClassFolderWriter(progress).write(items, pictures, directory)
            case ExportFormat.CROPPED_OBJECTS:
                return CroppedObjectWriter(options.crop_options, is_confidence_included).write(
                    items, pictures, directory
                )
