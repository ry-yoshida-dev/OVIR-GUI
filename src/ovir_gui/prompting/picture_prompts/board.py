from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

from edit_history import EditHistory

from ...media import FrameKey
from .exemplar_box import ExemplarBox
from .object_mark import ObjectMark
from .snapshot import PicturePrompts


class PicturePromptBoard:
    """
    Exemplar boxes and object marks the user draws on the pictures being recognized.

    Drawings are attached to class names like reference boxes, so they follow renames and are dropped with their
    class. Objects are numbered per media file, so a video tracker follows one object across every frame it is marked
    on. Edits made through ``edit`` are remembered per media file and can be undone and redone, until
    ``forget_steps_except`` drops those of a file.
    """

    def __init__(self) -> None:
        self._prompts: PicturePrompts = PicturePrompts()
        self._history: EditHistory[Path, PicturePrompts] = EditHistory()
        self._stepped_paths: set[Path] = set()

    @property
    def prompts(self) -> PicturePrompts:
        """
        Every drawing, detached from later edits.

        Returns
        -------
        PicturePrompts
            Exemplars and marks.
        """
        return self._prompts

    def drawings_of(self, path: Path) -> PicturePrompts:
        """
        Every drawing on one media file, detached from later edits.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        PicturePrompts
            Exemplars and marks of the file.
        """
        return self.prompts.restricted_to((path,))

    def edit(self, path: Path, change: Callable[["PicturePromptBoard"], object]) -> None:
        """
        Apply an edit to the drawings of one media file and remember the drawings before it for undoing.

        Parameters
        ----------
        path : Path
            Image or video file the edit changes.
        change : Callable[[PicturePromptBoard], object]
            Edit applied to this board; an error it raises is passed on and nothing is remembered.
        """
        before: PicturePrompts = self.drawings_of(path)
        change(self)
        if not before.has_same_drawings(self.drawings_of(path)):
            self._history.record(path, before)
            self._stepped_paths.add(path)

    def can_undo(self, path: Path) -> bool:
        """
        Whether a media file has an edit to undo.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        bool
            True when an earlier state is remembered.
        """
        return self._history.can_undo(path)

    def can_redo(self, path: Path) -> bool:
        """
        Whether a media file has an undone edit to apply again.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        bool
            True when an undone state is remembered.
        """
        return self._history.can_redo(path)

    def undo(self, path: Path) -> None:
        """
        Bring back the drawings of a media file as they were before its last edit.

        Parameters
        ----------
        path : Path
            Image or video file.

        Raises
        ------
        IndexError
            If the file has no edit to undo.
        """
        self._restore(path, self._history.undo(path, self.drawings_of(path)))

    def redo(self, path: Path) -> None:
        """
        Apply the last undone edit of a media file again.

        Parameters
        ----------
        path : Path
            Image or video file.

        Raises
        ------
        IndexError
            If the file has no undone edit.
        """
        self._restore(path, self._history.redo(path, self.drawings_of(path)))

    def forget_steps_except(self, paths: frozenset[Path]) -> None:
        """
        Forget the edit steps of every media file but the given ones, keeping the drawings themselves.

        Parameters
        ----------
        paths : frozenset[Path]
            Files whose steps are kept, e.g. those open or brought back by undoing their closing.
        """
        for path in self._stepped_paths - paths:
            self._history.forget(path)
        self._stepped_paths &= paths

    def next_object_id(self, path: Path) -> int:
        """
        Return the identifier of a new object on a media file.

        Parameters
        ----------
        path : Path
            Image or video file.

        Returns
        -------
        int
            One more than the largest identifier marked on the file, or 1.
        """
        return max((mark.object_id for mark in self._prompts.of_media(path).marks), default=0) + 1

    def add_exemplar(self, box: ExemplarBox) -> None:
        """
        Draw an exemplar box.

        Parameters
        ----------
        box : ExemplarBox
            Box to add.
        """
        self._prompts = replace(self._prompts, exemplars=(*self._prompts.exemplars, box))

    def remove_exemplar(self, frame_key: FrameKey, index: int) -> None:
        """
        Remove one exemplar box of a picture.

        Parameters
        ----------
        frame_key : FrameKey
            Picture of the box.
        index : int
            Position of the box among the boxes of the picture.

        Raises
        ------
        IndexError
            If the picture has no such box.
        """
        self.remove_drawings(frame_key, (index,), ())

    def remove_drawings(self, frame_key: FrameKey, exemplar_indices: Sequence[int], object_ids: Sequence[int]) -> None:
        """
        Remove several exemplar boxes and object marks of one picture at once.

        Parameters
        ----------
        frame_key : FrameKey
            Picture of the drawings.
        exemplar_indices : Sequence[int]
            Positions of the boxes among the boxes of the picture.
        object_ids : Sequence[int]
            Objects to unmark; those not marked there are skipped.

        Raises
        ------
        IndexError
            If the picture has no box at one of the positions; nothing is removed then.
        """
        on_picture: tuple[ExemplarBox, ...] = self._prompts.of(frame_key).exemplars
        for index in exemplar_indices:
            if not 0 <= index < len(on_picture):
                raise IndexError(f"exemplar index must be in [0, {len(on_picture)}). got {index}")
        removed: set[int] = {id(on_picture[index]) for index in exemplar_indices}
        self._prompts = PicturePrompts(
            exemplars=tuple(box for box in self._prompts.exemplars if id(box) not in removed),
            marks=tuple(
                mark
                for mark in self._prompts.marks
                if not (mark.frame_key == frame_key and mark.object_id in object_ids)
            ),
        )

    def set_mark(self, mark: ObjectMark) -> None:
        """
        Mark an object on a picture, replacing its earlier mark there.

        Every mark of the object on its media file takes the class of the new mark.

        Parameters
        ----------
        mark : ObjectMark
            Mark to store.
        """
        marks: dict[FrameKey, ObjectMark] = {}
        others: list[ObjectMark] = []
        for existing in self._prompts.marks:
            if existing.frame_key.path == mark.frame_key.path and existing.object_id == mark.object_id:
                marks[existing.frame_key] = existing.renamed(mark.class_name)
            else:
                others.append(existing)
        marks[mark.frame_key] = mark
        self._prompts = replace(self._prompts, marks=(*others, *marks.values()))

    def remove_mark(self, frame_key: FrameKey, object_id: int) -> None:
        """
        Remove the mark of one object on one picture.

        Parameters
        ----------
        frame_key : FrameKey
            Picture of the mark.
        object_id : int
            Object to unmark; nothing happens when it is not marked there.
        """
        self.remove_drawings(frame_key, (), (object_id,))

    def remove_object(self, path: Path, object_id: int) -> None:
        """
        Remove every mark of one object of a media file.

        Parameters
        ----------
        path : Path
            Image or video file.
        object_id : int
            Object to forget.
        """
        self._prompts = replace(
            self._prompts,
            marks=tuple(
                mark
                for mark in self._prompts.marks
                if not (mark.frame_key.path == path and mark.object_id == object_id)
            ),
        )

    def clear_picture(self, frame_key: FrameKey) -> None:
        """
        Remove every drawing of one picture.

        Parameters
        ----------
        frame_key : FrameKey
            Image or video frame.
        """
        self._prompts = PicturePrompts(
            exemplars=tuple(box for box in self._prompts.exemplars if box.frame_key != frame_key),
            marks=tuple(mark for mark in self._prompts.marks if mark.frame_key != frame_key),
        )

    def replace(self, prompts: PicturePrompts) -> None:
        """
        Replace every drawing, e.g. with the drawings remembered from the last session, and forget the edit steps.

        Parameters
        ----------
        prompts : PicturePrompts
            New drawings.
        """
        self._prompts = prompts
        self._history.clear()
        self._stepped_paths.clear()

    def rename_class(self, old_name: str, new_name: str) -> None:
        """
        Move the drawings of a renamed class to its new name.

        Parameters
        ----------
        old_name : str
            Previous class name.
        new_name : str
            Current class name.
        """
        self._prompts = self._prompts.with_class_renamed(old_name, new_name)
        self._history.revise(lambda state: state.with_class_renamed(old_name, new_name))

    def retain_classes(self, class_names: Sequence[str]) -> None:
        """
        Remove the drawings of classes that no longer exist.

        Parameters
        ----------
        class_names : Sequence[str]
            Current class names.
        """
        kept: tuple[str, ...] = tuple(class_names)
        self._prompts = self._prompts.with_classes(kept)
        self._history.revise(lambda state: state.with_classes(kept))

    def _restore(self, path: Path, drawings: PicturePrompts) -> None:
        self._prompts = PicturePrompts(
            exemplars=(
                *(box for box in self._prompts.exemplars if box.frame_key.path != path),
                *drawings.exemplars,
            ),
            marks=(*(mark for mark in self._prompts.marks if mark.frame_key.path != path), *drawings.marks),
        )
