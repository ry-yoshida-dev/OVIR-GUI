import csv
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from file_handler import FileName

from ...results import PixelBox
from ..choices.crop import CropOptions
from ..finding_cells import FindingCells
from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem


class CroppedObjectWriter:
    """
    Saves the box of every exported instance, widened by the crop margin, as its own image.

    Crops go to ``crops/<class>/``, ready to be classified, and ``crops.csv`` lists every crop with its source.
    Crops are clipped to their picture and widened to whole pixels; instances left without a pixel are skipped. The
    sources are never touched.
    """

    DIRECTORY_NAME: ClassVar[str] = "crops"
    TABLE_FILE_NAME: ClassVar[str] = "crops.csv"
    HEADER: ClassVar[tuple[str, ...]] = (
        "crop",
        "media",
        "frame",
        "seconds",
        "class",
        "matched_prompt",
        "confidence",
        "x_min",
        "y_min",
        "x_max",
        "y_max",
        "crop_x_min",
        "crop_y_min",
        "crop_x_max",
        "crop_y_max",
    )

    def __init__(self, crop_options: CropOptions, is_confidence_included: bool) -> None:
        """
        Crop with the settings of the export.

        Parameters
        ----------
        crop_options : CropOptions
            Image format and margin of the crops.
        is_confidence_included : bool
            Whether ``crops.csv`` carries the confidences.
        """
        self._crop_options: CropOptions = crop_options
        self._is_confidence_included: bool = is_confidence_included

    def write(self, items: Sequence[ExportItem], pictures: PictureFiles, directory: Path) -> tuple[Path, ...]:
        """
        Crop and save the instances.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures.
        pictures : PictureFiles
            Pixels and names of the pictures.
        directory : Path
            Output directory.

        Returns
        -------
        tuple[Path, ...]
            Written crops followed by ``crops.csv``.
        """
        crop_directory: Path = directory / self.DIRECTORY_NAME
        written: list[Path] = []
        rows: list[tuple[str, ...]] = []
        for item, picture in pictures.loaded(items):
            name: str = pictures.names.name_of(item.frame_key)
            for index, instance in enumerate(item.result.instances):
                region: PixelBox | None = self._crop_options.pixel_region(instance.box, picture.width, picture.height)
                if region is None:
                    continue
                folder: Path = crop_directory / FileName.cleaned(instance.class_name)
                folder.mkdir(parents=True, exist_ok=True)
                suffix: str = self._crop_options.image_format.suffix
                target: Path = pictures.targets.claim(folder / f"{name}_{index + 1:03d}{suffix}")
                with pictures.targets.writing(target) as partial:
                    self._crop_options.image_format.save(picture.crop(region.xyxy), partial)
                pictures.place(item.frame_key, target)
                written.append(target)
                rows.append(self._row(target.relative_to(directory), item, index, region))
        table_path: Path = directory / self.TABLE_FILE_NAME
        with (
            pictures.targets.writing(table_path) as partial,
            partial.open("w", encoding="utf-8", newline="") as table_file,
        ):
            csv.writer(table_file).writerows([self.HEADER, *rows])
        written.append(table_path)
        return tuple(written)

    def _row(self, crop_path: Path, item: ExportItem, index: int, region: PixelBox) -> tuple[str, ...]:
        cells: FindingCells = FindingCells(item.frame_key, item.seconds, item.result.finding_of(index))
        return (
            crop_path.as_posix(),
            *cells.leading,
            cells.confidence if self._is_confidence_included else "",
            *cells.corners,
            *(f"{value:.0f}" for value in region.xyxy),
        )
