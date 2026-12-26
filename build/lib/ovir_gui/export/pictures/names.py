import unicodedata
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from ...media import FrameKey


class PictureNames:
    """
    Name of every exported picture, unique in the whole export so files named after pictures never replace each other.

    A media file is named by its stem and a video frame by ``_f<frame>`` after it. Of several files whose pictures
    would share a name, such as ``cam1/0001.jpg`` and ``cam2/0001.jpg``, the first keeps its stem and the others are
    numbered, ``0001_2``. Names differing only in case or Unicode form count as the same, as they do for the file
    systems of macOS and Windows. ``classes``, the stem of the class list YOLO labels sit beside, is never given to a
    picture, so its labels never replace that list.
    """

    RESERVED_STEMS: ClassVar[frozenset[str]] = frozenset({"classes"})

    def __init__(self, frame_keys: Iterable[FrameKey]) -> None:
        """
        Name the pictures of an export.

        Parameters
        ----------
        frame_keys : Iterable[FrameKey]
            Exported pictures in export order.
        """
        suffixes: dict[Path, set[str]] = {}
        for frame_key in frame_keys:
            suffixes.setdefault(frame_key.path, {""}).add(frame_key.frame_suffix)
        self._stems: dict[Path, str] = {}
        taken: set[str] = {self.folded(stem) for stem in self.RESERVED_STEMS}
        clashing: list[Path] = []
        for path, path_suffixes in suffixes.items():
            names: set[str] = self._names(path.stem, path_suffixes)
            if not taken.isdisjoint(names):
                clashing.append(path)
                continue
            taken |= names
            self._stems[path] = path.stem
        latest_numbers: dict[str, int] = {}
        for path in clashing:
            number: int = latest_numbers.get(path.stem, 1) + 1
            while not taken.isdisjoint(self._names(f"{path.stem}_{number}", suffixes[path])):
                number += 1
            latest_numbers[path.stem] = number
            self._stems[path] = f"{path.stem}_{number}"
            taken |= self._names(self._stems[path], suffixes[path])

    @staticmethod
    def folded(name: str) -> str:
        """
        Form equal for names a file system may not tell apart.

        Parameters
        ----------
        name : str
            File name or path.

        Returns
        -------
        str
            Name in one case and Unicode form.
        """
        return unicodedata.normalize("NFC", name).casefold()

    def stem_of(self, media_path: Path) -> str:
        """
        Name of an exported media file.

        Parameters
        ----------
        media_path : Path
            Media file of one of the pictures given at construction.

        Returns
        -------
        str
            Stem of the file, numbered when another exported file has the same one.
        """
        return self._stems[media_path]

    def name_of(self, frame_key: FrameKey) -> str:
        """
        Name of an exported picture.

        Parameters
        ----------
        frame_key : FrameKey
            One of the pictures given at construction.

        Returns
        -------
        str
            Name of its media file, followed by ``_f<frame>`` for a video frame.
        """
        return f"{self.stem_of(frame_key.path)}{frame_key.frame_suffix}"

    @classmethod
    def _names(cls, stem: str, suffixes: Iterable[str]) -> set[str]:
        return {cls.folded(f"{stem}{suffix}") for suffix in suffixes}
