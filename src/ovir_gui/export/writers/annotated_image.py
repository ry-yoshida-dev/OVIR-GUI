from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from ..overlay_renderer import OverlayRenderer
from ..pictures.files import PictureFiles
from ..pictures.item import ExportItem


class AnnotatedImageWriter:
    """
    Saves every exported picture with its exported findings drawn, as JPEG in ``annotated/``; never over a source.

    A picture larger than JPEG allows is saved as PNG.
    """

    DIRECTORY_NAME: ClassVar[str] = "annotated"
    JPEG_QUALITY: ClassVar[int] = 90
    JPEG_MAXIMUM_SIDE: ClassVar[int] = 65_500

    def __init__(self, renderer: OverlayRenderer) -> None:
        """
        Save pictures drawn by a renderer.

        Parameters
        ----------
        renderer : OverlayRenderer
            Drawing of the findings.
        """
        self._renderer: OverlayRenderer = renderer

    def write(self, items: Sequence[ExportItem], pictures: PictureFiles, directory: Path) -> tuple[Path, ...]:
        """
        Draw and save the pictures.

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
            Written files.
        """
        target_directory: Path = directory / self.DIRECTORY_NAME
        written: list[Path] = []
        for item, picture in pictures.loaded(items):
            name: str = pictures.names.name_of(item.frame_key)
            suffix: str = ".jpg" if max(picture.size) <= self.JPEG_MAXIMUM_SIDE else ".png"
            target: Path = pictures.targets.claim(target_directory / f"{name}{suffix}")
            with pictures.targets.writing(target) as partial:
                self._renderer.render(picture, item.result, item.labels).save(partial, quality=self.JPEG_QUALITY)
            written.append(target)
        return tuple(written)
