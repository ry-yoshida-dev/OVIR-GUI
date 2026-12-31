from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import ClassVar

from ...media import FrameKey
from .exemplar_box import ExemplarBox
from .frame import FramePrompt
from .object_mark import ObjectMark


@dataclass(frozen=True, eq=False)
class PicturePrompts:
    """
    Every exemplar box and object mark drawn on the open pictures, detached from later edits.

    The drawings are indexed by picture and by media file the first time they are looked up, so looking up every
    picture of a long list costs one pass over the drawings.

    Attributes
    ----------
    exemplars : tuple[ExemplarBox, ...]
        Exemplar boxes in drawing order.
    marks : tuple[ObjectMark, ...]
        Object marks, at most one per picture and object.

    Raises
    ------
    ValueError
        If an object is marked twice on the same picture.
    """

    NOTHING_DRAWN: ClassVar[FramePrompt] = FramePrompt()

    exemplars: tuple[ExemplarBox, ...] = ()
    marks: tuple[ObjectMark, ...] = ()

    def __post_init__(self) -> None:
        identities: list[tuple[FrameKey, int]] = [(mark.frame_key, mark.object_id) for mark in self.marks]
        if len(set(identities)) != len(identities):
            raise ValueError("an object can be marked only once per picture.")

    def get_frame_prompt(self, frame_key: FrameKey) -> FramePrompt:
        """
        Return what is drawn on one picture.

        Parameters
        ----------
        frame_key : FrameKey
            Image or video frame.

        Returns
        -------
        FramePrompt
            Exemplars and marks of the picture.
        """
        return self._by_picture.get(frame_key, self.NOTHING_DRAWN)

    def get_media_prompt(self, path: Path) -> FramePrompt:
        """
        Return what is drawn on every frame of one media file.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        FramePrompt
            Exemplars and marks of the file, marks ordered by frame and object.
        """
        return self._by_media.get(path, self.NOTHING_DRAWN)

    def relevant_to(self, frame_key: FrameKey, is_sequential: bool) -> FramePrompt:
        """
        Return what the result of one picture depends on.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized picture.
        is_sequential : bool
            Whether the model follows objects through a video, so every frame depends on the whole file.

        Returns
        -------
        FramePrompt
            Drawings of the picture, or of its whole file for a sequential model.
        """
        return self.get_media_prompt(frame_key.path) if is_sequential else self.get_frame_prompt(frame_key)

    def marked_keys(self, path: Path) -> tuple[FrameKey, ...]:
        """
        Pictures of one media file holding object marks.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        tuple[FrameKey, ...]
            Marked pictures in frame order.
        """
        return tuple(dict.fromkeys(mark.frame_key for mark in self.get_media_prompt(path).marks))

    def restricted_to(self, paths: Iterable[Path]) -> "PicturePrompts":
        """
        Drawings on some media files only.

        Parameters
        ----------
        paths : Iterable[Path]
            Files to keep.

        Returns
        -------
        PicturePrompts
            Exemplars and marks of the files.
        """
        kept: frozenset[Path] = frozenset(paths)
        return PicturePrompts(
            exemplars=tuple(box for box in self.exemplars if box.frame_key.path in kept),
            marks=tuple(mark for mark in self.marks if mark.frame_key.path in kept),
        )

    def has_same_drawings(self, other: "PicturePrompts") -> bool:
        """
        Whether two copies hold the same drawings, exemplars in the same order.

        Parameters
        ----------
        other : PicturePrompts
            Copy to compare with.

        Returns
        -------
        bool
            True when nothing differs.
        """
        return self.exemplars == other.exemplars and frozenset(self.marks) == frozenset(other.marks)

    def with_class_renamed(self, old_name: str, new_name: str) -> "PicturePrompts":
        """
        Drawings with one class name replaced.

        Parameters
        ----------
        old_name : str
            Previous class name.
        new_name : str
            Current class name.

        Returns
        -------
        PicturePrompts
            Copy whose drawings of ``old_name`` belong to ``new_name``.
        """
        return PicturePrompts(
            exemplars=tuple(box.renamed(new_name) if box.class_name == old_name else box for box in self.exemplars),
            marks=tuple(mark.renamed(new_name) if mark.class_name == old_name else mark for mark in self.marks),
        )

    def with_classes(self, class_names: Iterable[str]) -> "PicturePrompts":
        """
        Drawings of some classes only.

        Parameters
        ----------
        class_names : Iterable[str]
            Classes to keep.

        Returns
        -------
        PicturePrompts
            Copy without the drawings of other classes.
        """
        kept: frozenset[str] = frozenset(class_names)
        return PicturePrompts(
            exemplars=tuple(box for box in self.exemplars if box.class_name in kept),
            marks=tuple(mark for mark in self.marks if mark.class_name in kept),
        )

    def without_classes(self, class_names: Iterable[str]) -> "PicturePrompts":
        """
        Drawings of every class but some.

        Parameters
        ----------
        class_names : Iterable[str]
            Classes to leave out.

        Returns
        -------
        PicturePrompts
            Copy holding the drawings of the other classes only.
        """
        left_out: frozenset[str] = frozenset(class_names)
        return PicturePrompts(
            exemplars=tuple(box for box in self.exemplars if box.class_name not in left_out),
            marks=tuple(mark for mark in self.marks if mark.class_name not in left_out),
        )

    @cached_property
    def _by_picture(self) -> dict[FrameKey, FramePrompt]:
        return self._grouped(lambda frame_key: frame_key)

    @cached_property
    def _by_media(self) -> dict[Path, FramePrompt]:
        return self._grouped(lambda frame_key: frame_key.path)

    def _grouped[GroupT](self, group_of: Callable[[FrameKey], GroupT]) -> dict[GroupT, FramePrompt]:
        exemplars: dict[GroupT, list[ExemplarBox]] = {}
        for box in self.exemplars:
            exemplars.setdefault(group_of(box.frame_key), []).append(box)
        marks: dict[GroupT, list[ObjectMark]] = {}
        for mark in sorted(self.marks, key=lambda mark: (mark.frame_key.sort_key(), mark.object_id)):
            marks.setdefault(group_of(mark.frame_key), []).append(mark)
        return {
            group: FramePrompt(exemplars=tuple(exemplars.get(group, ())), marks=tuple(marks.get(group, ())))
            for group in exemplars.keys() | marks.keys()
        }
