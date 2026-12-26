import json
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import ClassVar

from ...media import FrameKey, MediaItem
from ...results import RecognitionTask
from ..choices.crop import CropOptions
from ..choices.format import ExportFormat
from ..options import ExportOptions
from ..pictures.item import ExportItem
from ..pictures.names import PictureNames
from ..results import ResultExporter
from .label import LabelPreview


class LabelPreviewer:
    """
    Shows the label file of an export before it is written.

    The export is written into a temporary directory and its label file read back, so the preview is exactly what the
    export writes.

    Formats writing one file per picture or copying the pictures are written for the shown picture only, the first
    exported one when it is not exported, and the others for the first ``MAXIMUM_PICTURES`` pictures. Picture files the
    labels merely refer to are not written. The label file is the text file of that picture, else the first text file
    other than a class list, else the class list; without any text file the written files are listed.
    """

    TEXT_SUFFIXES: ClassVar[frozenset[str]] = frozenset({".json", ".jsonl", ".txt", ".csv", ".xml"})
    CLASS_LIST_FILE_NAME: ClassVar[str] = "classes.txt"
    MAXIMUM_CHARACTERS: ClassVar[int] = 1_000_000
    MAXIMUM_PICTURES: ClassVar[int] = 200

    def __init__(self, media: Mapping[Path, MediaItem]) -> None:
        """
        Preview exports of open media.

        Parameters
        ----------
        media : Mapping[Path, MediaItem]
            Open media, copied so the preview can be written off the owning thread.
        """
        self._media: dict[Path, MediaItem] = dict(media)

    def preview(
        self,
        items: Sequence[ExportItem],
        task: RecognitionTask,
        shown_key: FrameKey | None,
        export_format: ExportFormat,
        is_confidence_included: bool,
        crop_options: CropOptions,
        class_names: Sequence[str],
        output_directory: Path,
    ) -> LabelPreview:
        """
        Write the export and read its label file.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures with their selected findings.
        task : RecognitionTask
            Task of the results.
        shown_key : FrameKey | None
            Picture shown in the viewer.
        export_format : ExportFormat
            Format written.
        is_confidence_included : bool
            Whether confidences are written.
        crop_options : CropOptions
            Image format and margin of cropped objects.
        class_names : Sequence[str]
            Current classes in id order.
        output_directory : Path
            Directory the export would write to, which the labels refer to pictures relative to; nothing is written
            there.

        Returns
        -------
        LabelPreview
            Label file and its text; an empty file name and text when no picture is exported.

        Raises
        ------
        ValueError
            If the format does not fit the task.
        OSError
            If a file cannot be written or read.
        """
        is_shown_only: bool = export_format.is_written_per_picture or export_format.is_picture_copied
        if not items:
            return self._preview("", "", is_shown_only, False)
        previewed: Sequence[ExportItem] = items[: self.MAXIMUM_PICTURES]
        if is_shown_only:
            previewed = [item for item in items if item.frame_key == shown_key] or items[:1]
        is_cut: bool = not is_shown_only and len(previewed) < len(items)
        names: PictureNames = PictureNames(item.frame_key for item in items)
        # Classes only a result reports, as a renamed one, follow in the order of all exported pictures.
        all_class_names: tuple[str, ...] = tuple(
            dict.fromkeys((*class_names, *(name for item in items for name in item.result.class_names)))
        )
        with tempfile.TemporaryDirectory(prefix="ovir_label_preview_") as temporary:
            staging: Path = Path(temporary).resolve()
            options: ExportOptions = ExportOptions(
                export_format=export_format,
                output_directory=output_directory,
                is_confidence_included=is_confidence_included,
                crop_options=crop_options,
            )
            written: tuple[Path, ...] = ResultExporter(self._media, {}, False).write_labels(
                previewed, task, options, all_class_names, names, staging
            )
            stems: frozenset[str] = frozenset(names.name_of(item.frame_key) for item in previewed)
            label_path: Path | None = self._label_path(written, stems)
            if label_path is None:
                listing: str = "".join(f"{path.relative_to(output_directory).as_posix()}\n" for path in written)
                return self._preview("", listing, is_shown_only, is_cut)
            return self._preview(
                label_path.relative_to(output_directory).as_posix(),
                self._readable(staging / label_path.relative_to(output_directory)),
                is_shown_only,
                is_cut,
            )

    def _label_path(self, written_paths: Sequence[Path], stems: frozenset[str]) -> Path | None:
        texts: list[Path] = [path for path in written_paths if path.suffix.lower() in self.TEXT_SUFFIXES]
        for path in texts:
            if path.stem in stems:
                return path
        for path in texts:
            if path.name != self.CLASS_LIST_FILE_NAME:
                return path
        return texts[0] if texts else None

    @staticmethod
    def _readable(path: Path) -> str:
        text: str = path.read_text(encoding="utf-8-sig")
        if path.suffix.lower() != ".json":
            return text
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False) + "\n"

    def _preview(self, file_name: str, text: str, is_shown_only: bool, is_cut: bool) -> LabelPreview:
        is_text_cut: bool = len(text) > self.MAXIMUM_CHARACTERS
        return LabelPreview(
            file_name=file_name,
            text=text[: self.MAXIMUM_CHARACTERS] if is_text_cut else text,
            is_shown_picture_only=is_shown_only,
            is_truncated=is_cut or is_text_cut,
        )
