import shutil
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import ClassVar

from PIL import Image

from ...media import FrameKey, MediaItem, PictureLoader
from ..progress import ExportProgress
from .identity import PictureIdentity
from .item import ExportItem
from .names import PictureNames
from .staged_output import StagedOutput
from .targets import ExportTargets


class PictureFiles:
    """
    Image file of every exported picture: the image itself, or a file written for the export.

    Video frames are written to ``frames/<video>/<video>_f<frame>.jpg``, read in one pass per video. An image clashing
    with another one in the exported format is copied to ``images/`` under its unique name, so the format can refer to
    it. Pictures that cannot be read are remembered as skipped. Every picture copied or read advances the progress of
    the export, which stops it there once it was cancelled.
    """

    FRAME_DIRECTORY_NAME: ClassVar[str] = "frames"
    IMAGE_DIRECTORY_NAME: ClassVar[str] = "images"
    JPEG_QUALITY: ClassVar[int] = 92

    def __init__(
        self,
        media: Mapping[Path, MediaItem],
        names: PictureNames,
        progress: ExportProgress | None = None,
        staging: StagedOutput | None = None,
    ) -> None:
        """
        Prepare for pictures of the open media; no file is written yet.

        Parameters
        ----------
        media : Mapping[Path, MediaItem]
            Open media, telling videos apart.
        names : PictureNames
            Unique name of every exported picture.
        progress : ExportProgress | None
            Progress of the export advanced by every picture copied or read; ``None`` follows nothing.
        staging : StagedOutput | None, optional
            Where the files of the output directory are written instead; ``None`` writes them in place.
        """
        self._progress: ExportProgress = progress or ExportProgress()
        self._media: dict[Path, MediaItem] = dict(media)
        self._names: PictureNames = names
        self._targets: ExportTargets = ExportTargets(self._media, staging)
        self._paths: dict[FrameKey, Path] = {}
        self._written_paths: list[Path] = []
        self._skipped_keys: dict[FrameKey, None] = {}
        self._placed_paths: dict[FrameKey, list[Path]] = {}

    @property
    def names(self) -> PictureNames:
        """
        Names of the exported pictures.

        Returns
        -------
        PictureNames
            Names given at construction.
        """
        return self._names

    @property
    def targets(self) -> ExportTargets:
        """
        Files the export writes.

        Returns
        -------
        ExportTargets
            Reservations shared by every writer of the export.
        """
        return self._targets

    @property
    def written_paths(self) -> tuple[Path, ...]:
        """
        Picture files written so far.

        Returns
        -------
        tuple[Path, ...]
            Files in writing order.
        """
        return tuple(self._written_paths)

    @property
    def skipped_keys(self) -> frozenset[FrameKey]:
        """
        Pictures left out so far because they could not be read.

        Returns
        -------
        frozenset[FrameKey]
            Unreadable pictures.
        """
        return frozenset(self._skipped_keys)

    @property
    def placed_paths(self) -> Mapping[FrameKey, Sequence[Path]]:
        """
        Files noted by ``place``.

        Returns
        -------
        Mapping[FrameKey, Sequence[Path]]
            Files of every picture that has one, in writing order.
        """
        return self._placed_paths

    def place(self, frame_key: FrameKey, path: Path) -> None:
        """
        Note a file written of a picture into the folder of a class.

        Parameters
        ----------
        frame_key : FrameKey
            Exported picture.
        path : Path
            Written file.
        """
        self._placed_paths.setdefault(frame_key, []).append(path)

    def skip(self, frame_key: FrameKey) -> None:
        """
        Remember that a picture is left out because it cannot be read.

        Parameters
        ----------
        frame_key : FrameKey
            Exported picture.
        """
        self._skipped_keys[frame_key] = None

    def prepare(self, frame_keys: Sequence[FrameKey], identity: PictureIdentity, directory: Path) -> None:
        """
        Write the files of the pictures that need one of their own.

        Parameters
        ----------
        frame_keys : Sequence[FrameKey]
            Exported pictures.
        identity : PictureIdentity
            What the format refers to a picture by.
        directory : Path
            Directory receiving ``frames/`` and ``images/``.

        Raises
        ------
        OSError
            If a file cannot be written.
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        self.plan(frame_keys, identity, directory)
        copied: list[tuple[FrameKey, Path]] = [
            (frame_key, target)
            for frame_key, target in self._paths.items()
            if frame_key.frame_index is None and target != frame_key.path
        ]
        frames: list[FrameKey] = sorted(
            (key for key in self._paths if key.frame_index is not None), key=FrameKey.sort_key
        )
        if not copied and not frames:
            return
        self._progress.begin("Copying", len(copied) + len(frames))
        for frame_key, target in copied:
            if frame_key.path.is_file():
                with self._targets.writing(target) as partial:
                    shutil.copyfile(frame_key.path, partial)
                self._written_paths.append(target)
            else:
                self.skip(frame_key)
            self._progress.advance()
        for frame_key, picture in self._loaded(frames):
            frame_target: Path = self._paths[frame_key]
            with self._targets.writing(frame_target) as partial:
                picture.save(partial, quality=self.JPEG_QUALITY)
            self._written_paths.append(frame_target)

    def skip_missing(self) -> None:
        """Leave out the pictures whose file does not exist, for a format that copies the files."""
        for frame_key, path in self._paths.items():
            if not path.is_file():
                self.skip(frame_key)

    def plan(self, frame_keys: Sequence[FrameKey], identity: PictureIdentity, directory: Path) -> None:
        """
        Decide the file of every picture without writing any, e.g. for a preview of the labels referring to them.

        Parameters
        ----------
        frame_keys : Sequence[FrameKey]
            Exported pictures.
        identity : PictureIdentity
            What the format refers to a picture by.
        directory : Path
            Directory that would receive ``frames/`` and ``images/``.
        """
        file_names: set[str] = {
            PictureNames.folded(f"{self._names.name_of(key)}.jpg") for key in frame_keys if key.frame_index is not None
        }
        for frame_key in frame_keys:
            path: Path = frame_key.path
            name: str = self._names.name_of(frame_key)
            if frame_key.frame_index is not None:
                frame_directory: Path = directory / self.FRAME_DIRECTORY_NAME / self._names.stem_of(path)
                self._paths[frame_key] = self._targets.claim(frame_directory / f"{name}.jpg")
                continue
            is_clashing: bool
            match identity:
                case PictureIdentity.PATH:
                    is_clashing = False
                case PictureIdentity.FILE_NAME:
                    folded_name: str = PictureNames.folded(path.name)
                    is_clashing = folded_name in file_names
                    file_names.add(folded_name)
                case PictureIdentity.STEM:
                    is_clashing = name != path.stem
            self._paths[frame_key] = (
                self._targets.claim(directory / self.IMAGE_DIRECTORY_NAME / f"{name}{path.suffix}")
                if is_clashing
                else path
            )

    def path_of(self, frame_key: FrameKey) -> Path | None:
        """
        Image file of a picture.

        Parameters
        ----------
        frame_key : FrameKey
            Exported picture.

        Returns
        -------
        Path | None
            ``None`` when the picture could not be read.
        """
        return None if frame_key in self._skipped_keys else self._paths.get(frame_key)

    def loaded(self, items: Sequence[ExportItem]) -> Iterator[tuple[ExportItem, Image.Image]]:
        """
        Read the pixels of exported pictures, leaving out the unreadable ones.

        Parameters
        ----------
        items : Sequence[ExportItem]
            Exported pictures.

        Yields
        ------
        tuple[ExportItem, Image.Image]
            Each readable picture with its RGB pixels, ordered by path and frame.

        Raises
        ------
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        by_key: dict[FrameKey, ExportItem] = {item.frame_key: item for item in items}
        for frame_key, picture in self._loaded(sorted(by_key, key=FrameKey.sort_key)):
            yield by_key[frame_key], picture

    def _loaded(self, frame_keys: Sequence[FrameKey]) -> Iterator[tuple[FrameKey, Image.Image]]:
        for loaded in PictureLoader(self._media).load(frame_keys):
            self._progress.advance()
            picture: Image.Image | Exception = loaded.image_or_error
            if isinstance(picture, Exception):
                self.skip(loaded.frame_key)
                continue
            yield loaded.frame_key, picture
