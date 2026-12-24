from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

import numpy as np
from PIL import Image

from ...results import RecognizedInstance
from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem
from ..progress import ExportProgress


class MaskImageWriter:
    """
    Writes label maps of exported instances as PNG images.

    ``masks/<picture>_classes.png`` holds the class of every pixel (class id + 1, 0 for background, 8-bit) and
    ``masks/<picture>_instances.png`` the instance (1-based, 0 for background, 16-bit); where instances overlap, the
    more confident one wins. ``classes.txt`` lists the classes in id order.
    """

    MASK_DIRECTORY_NAME: ClassVar[str] = "masks"
    CLASSES_FILE_NAME: ClassVar[str] = "classes.txt"

    def __init__(self, progress: ExportProgress | None = None) -> None:
        """
        Write as a part of an export.

        Parameters
        ----------
        progress : ExportProgress | None, optional
            Progress of the export, stopping it once cancelled; ``None`` follows nothing.
        """
        self._progress: ExportProgress = progress or ExportProgress()

    def write(
        self, items: Sequence[ExportItem], pictures: PictureFiles, class_names: Sequence[str], directory: Path
    ) -> tuple[Path, ...]:
        """
        Write the label maps.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures.
        pictures : PictureFiles
            Image file of every picture, naming its maps.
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
            If more than 255 classes are exported.
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        names: list[str] = list(class_names)
        for item in items:
            for instance in item.result.instances:
                if instance.class_name not in names:
                    names.append(instance.class_name)
        if len(names) > 255:
            raise ValueError("class maps hold at most 255 classes.")
        mask_directory: Path = directory / self.MASK_DIRECTORY_NAME
        mask_directory.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for item in items:
            self._progress.check()
            if pictures.path_of(item.frame_key) is None:
                continue
            width: int = item.result.image_size.width
            height: int = item.result.image_size.height
            class_map: np.ndarray = np.zeros((height, width), dtype=np.uint8)
            instance_map: np.ndarray = np.zeros((height, width), dtype=np.uint16)
            order: list[int] = sorted(
                range(len(item.result.instances)), key=lambda index: item.result.instances[index].confidence
            )
            for index in order:
                self._progress.check()
                drawn: RecognizedInstance = item.result.instances[index]
                if drawn.mask is None:
                    continue
                area, region = drawn.mask.region_in(width, height)
                class_map[area][region] = names.index(drawn.class_name) + 1
                instance_map[area][region] = index + 1
            name: str = pictures.names.name_of(item.frame_key)
            class_path: Path = pictures.targets.claim(mask_directory / f"{name}_classes.png")
            instance_path: Path = pictures.targets.claim(mask_directory / f"{name}_instances.png")
            with pictures.targets.writing(class_path) as partial:
                Image.fromarray(class_map, mode="L").save(partial)
            with pictures.targets.writing(instance_path) as partial:
                Image.fromarray(instance_map).save(partial)
            written.extend((class_path, instance_path))
        classes_path: Path = directory / self.CLASSES_FILE_NAME
        with pictures.targets.writing(classes_path) as partial:
            partial.write_text("".join(f"{name}\n" for name in names), encoding="utf-8")
        written.append(classes_path)
        return tuple(written)
