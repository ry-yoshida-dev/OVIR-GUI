from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path

from PIL import Image

from ...prompting import (
    PicturePromptBoard,
    PicturePrompts,
    PromptSignature,
    ReferenceBoard,
    ReferenceBox,
    ReferenceImage,
)
from ...results import RecognitionTask
from ...storage import ClassSet, ClassSetStore
from ...vocabulary import ClassColors, ClassDefinition
from ..recognition.settings import RecognitionSettings
from .task import TaskClasses


class ClassWorkbench:
    """
    Classes to recognize, with the class set they belong to, kept apart for every task.

    The classes and their phrases and reference images are edited by class id.

    Every property and edit acts on the classes of the current task of the settings, so switching tasks shows the
    classes last used for that task. Edits that would break the vocabulary rules raise ``ValueError`` and change
    nothing. Reference boxes, and the exemplar boxes and object marks drawn on pictures, follow their class when it is
    renamed and are dropped with it. The workbench remembers the saved class set the classes of each task were last
    loaded from or saved to, and whether they were edited since.
    """

    def __init__(
        self,
        class_set_store: ClassSetStore,
        settings: RecognitionSettings,
        class_renamed: Callable[[ClassDefinition, ClassDefinition], None],
    ) -> None:
        """
        Start without classes; ``restore`` brings back those of each task.

        Parameters
        ----------
        class_set_store : ClassSetStore
            Saved class sets, shared by every task.
        settings : RecognitionSettings
            Settings naming the current task.
        class_renamed : Callable[[ClassDefinition, ClassDefinition], None]
            Told the class of the current task before and after it was renamed, so that what is kept by class name
            elsewhere follows.
        """
        self._class_set_store: ClassSetStore = class_set_store
        self._settings: RecognitionSettings = settings
        self._class_renamed: Callable[[ClassDefinition, ClassDefinition], None] = class_renamed
        self._task_classes: dict[RecognitionTask, TaskClasses] = {task: TaskClasses() for task in RecognitionTask}

    @property
    def classes(self) -> tuple[ClassDefinition, ...]:
        """
        Classes of the current task in class-id order.

        Returns
        -------
        tuple[ClassDefinition, ...]
            Every class.
        """
        return self._current.vocabulary.classes

    @property
    def class_names(self) -> tuple[str, ...]:
        """
        Class names in class-id order.

        Returns
        -------
        tuple[str, ...]
            Name of every class.
        """
        return self._current.vocabulary.class_names

    def class_colors(self) -> dict[str, str]:
        """
        Color of every current class, by class id.

        Returns
        -------
        dict[str, str]
            ``#rrggbb`` per class name.
        """
        return {name: ClassColors.hex_of(index) for index, name in enumerate(self.class_names)}

    @property
    def picture_prompts_by_task(self) -> dict[RecognitionTask, PicturePrompts]:
        """
        Exemplar boxes and object marks drawn for the classes of every task.

        Returns
        -------
        dict[RecognitionTask, PicturePrompts]
            Drawings per task.
        """
        return {task: classes.picture_board.prompts for task, classes in self._task_classes.items()}

    @property
    def picture_board(self) -> PicturePromptBoard:
        """
        Exemplar boxes and object marks drawn on the pictures for the classes.

        Returns
        -------
        PicturePromptBoard
            Drawings; they follow renamed classes and are dropped with removed ones.
        """
        return self._current.picture_board

    def forget_drawing_steps_except(self, paths: Mapping[RecognitionTask, frozenset[Path]]) -> None:
        """
        Forget the undo and redo steps of the drawings on every media file but the given ones of each task.

        Parameters
        ----------
        paths : Mapping[RecognitionTask, frozenset[Path]]
            Files whose steps are kept, per task; a task left out keeps none.
        """
        for task, classes in self._task_classes.items():
            classes.picture_board.forget_steps_except(paths.get(task, frozenset()))

    @property
    def reference_board(self) -> ReferenceBoard:
        """
        Reference boxes of the classes.

        Returns
        -------
        ReferenceBoard
            Board holding every reference box and image.
        """
        return self._current.reference_board

    @property
    def class_signature(self) -> PromptSignature:
        """
        What the classes query with their phrases and reference images, without drawings and whatever the model.

        Returns
        -------
        PromptSignature
            Phrases and reference boxes of every class.
        """
        return self._current.reference_board.signature_of(self._current.vocabulary.classes)

    @property
    def class_set_store(self) -> ClassSetStore:
        """
        Saved class sets.

        Returns
        -------
        ClassSetStore
            Store given at construction.
        """
        return self._class_set_store

    @property
    def class_set_name(self) -> str:
        """
        Saved class set the classes were last loaded from or saved to.

        Returns
        -------
        str
            Set name; empty for classes not tied to a saved set or when the set no longer exists.
        """
        if self._current.class_set_name and not self._class_set_store.has_class_set(self._current.class_set_name):
            return ""
        return self._current.class_set_name

    @property
    def is_edited(self) -> bool:
        """
        Whether the classes changed since they were restored, loaded or saved.

        Returns
        -------
        bool
            True after any edit of classes, phrases or reference images.
        """
        return self._current.is_edited

    @property
    def is_unsaved(self) -> bool:
        """
        Whether replacing the classes would lose work.

        Returns
        -------
        bool
            True when classes exist and are edited or not tied to a saved set.
        """
        return bool(self.classes) and (self._current.is_edited or not self.class_set_name)

    def class_set_of(self, task: RecognitionTask) -> ClassSet:
        """
        Classes of one task with their reference images, detached from later edits.

        Parameters
        ----------
        task : RecognitionTask
            Task to look up.

        Returns
        -------
        ClassSet
            Classes, phrases and reference images.
        """
        classes: TaskClasses = self._task_classes[task]
        return ClassSet.of(classes.vocabulary.classes, classes.reference_board)

    def restore(self, task: RecognitionTask, class_set: ClassSet, picture_prompts: PicturePrompts) -> None:
        """
        Replace every class and drawing of one task, e.g. with those of the last run, without marking them edited.

        Parameters
        ----------
        task : RecognitionTask
            Task the classes belong to.
        class_set : ClassSet
            Classes in class-id order with their reference images.
        picture_prompts : PicturePrompts
            Drawings of the task; those of classes not listed are dropped.
        """
        classes: TaskClasses = self._task_classes[task]
        classes.picture_board.replace(picture_prompts)
        self._replace_with(classes, class_set)
        classes.class_set_name = ""
        classes.is_edited = False

    def set_classes(self, definitions: Iterable[ClassDefinition]) -> None:
        """
        Replace every class, keeping the reference images of the classes still listed.

        Parameters
        ----------
        definitions : Iterable[ClassDefinition]
            Classes in class-id order; repeated names and phrases already used by an earlier class are dropped.
        """
        self._replace(definitions)
        self._current.is_edited = True

    def add_class(self, position: int, text: str) -> int:
        """
        Insert a class written ``name`` or ``name: phrase, phrase``.

        Parameters
        ----------
        position : int
            Class id of the new class; clamped to the end.
        text : str
            Class as written in a class list file.

        Returns
        -------
        int
            Class id of the new class.

        Raises
        ------
        ValueError
            If the class is invalid, its name is taken or a phrase queries another class.
        """
        self._current.vocabulary.insert(position, ClassDefinition.parse(text))
        self._current.is_edited = True
        return min(position, len(self._current.vocabulary) - 1)

    def add_phrases(self, class_index: int, position: int, text: str) -> None:
        """
        Insert comma-separated phrases into one class.

        Parameters
        ----------
        class_index : int
            Class id.
        position : int
            Position of the first new phrase within the class; clamped to the end.
        text : str
            Phrases separated by ``,``.

        Raises
        ------
        ValueError
            If no phrase is given, or a phrase is invalid or queries another class.
        IndexError
            If the class does not exist.
        """
        phrases: tuple[str, ...] = ClassDefinition.split_phrases(text)
        if not phrases:
            raise ValueError("Type at least one prompt.")
        self._require_class(class_index)
        self._current.vocabulary.insert_phrases(class_index, position, phrases)
        self._current.is_edited = True

    def rename_class(self, class_index: int, name: str) -> None:
        """
        Rename one class; its reference images, drawings and review minimums follow.

        Parameters
        ----------
        class_index : int
            Class id.
        name : str
            New name.

        Raises
        ------
        ValueError
            If the name is invalid or taken.
        IndexError
            If the class does not exist.
        """
        self._require_class(class_index)
        previous: ClassDefinition = self._current.vocabulary.rename_class(class_index, name)
        self._current.reference_board.rename_class(previous.name, self._current.vocabulary.class_names[class_index])
        self._current.picture_board.rename_class(previous.name, self._current.vocabulary.class_names[class_index])
        self._current.is_edited = True
        self._class_renamed(previous, self._current.vocabulary.classes[class_index])

    def rename_phrase(self, class_index: int, phrase_index: int, phrase: str) -> None:
        """
        Replace one phrase of a class.

        Parameters
        ----------
        class_index : int
            Class id.
        phrase_index : int
            Position of the phrase in the class.
        phrase : str
            New phrase.

        Raises
        ------
        ValueError
            If the phrase is invalid or queries another class.
        IndexError
            If the class or phrase does not exist.
        """
        self._require_phrase(class_index, phrase_index)
        self._current.vocabulary.rename_phrase(class_index, phrase_index, phrase)
        self._current.is_edited = True

    def remove(
        self,
        class_indices: Iterable[int],
        phrase_indices: Mapping[int, Iterable[int]],
        reference_images: Sequence[tuple[int, ReferenceImage]],
    ) -> None:
        """
        Remove classes, phrases and reference images at once.

        Parameters
        ----------
        class_indices : Iterable[int]
            Class ids of the classes to remove.
        phrase_indices : Mapping[int, Iterable[int]]
            Positions of the phrases to remove, per class id.
        reference_images : Sequence[tuple[int, ReferenceImage]]
            Class id and reference image of each visual query to remove.
        """
        class_names: tuple[str, ...] = self.class_names
        for class_index, reference_image in reference_images:
            if 0 <= class_index < len(class_names):
                self._current.reference_board.remove_reference_image(class_names[class_index], reference_image)
        for class_index, positions in phrase_indices.items():
            if 0 <= class_index < len(class_names):
                self._current.vocabulary.remove_phrases(class_index, positions)
        self._current.vocabulary.remove_classes(class_indices)
        self._current.reference_board.retain_classes(self._current.vocabulary.class_names)
        self._current.picture_board.retain_classes(self._current.vocabulary.class_names)
        self._current.is_edited = True

    def move_phrase(self, class_index: int, phrase_index: int, target_class_index: int, position: int) -> None:
        """
        Move one phrase to a position in the same or another class.

        Parameters
        ----------
        class_index : int
            Class id the phrase belongs to.
        phrase_index : int
            Position of the phrase in its class.
        target_class_index : int
            Class id to move the phrase to.
        position : int
            Position in the target class, counted before the phrase is taken out.

        Raises
        ------
        IndexError
            If a class or the phrase does not exist.
        """
        self._require_phrase(class_index, phrase_index)
        self._require_class(target_class_index)
        self._current.vocabulary.move_phrase(class_index, phrase_index, target_class_index, position)
        self._current.is_edited = True

    def promote_phrase(self, class_index: int, phrase_index: int, position: int) -> int:
        """
        Turn one phrase into a class of its own.

        Parameters
        ----------
        class_index : int
            Class id the phrase belongs to.
        phrase_index : int
            Position of the phrase in its class.
        position : int
            Class id of the new class; clamped to the end.

        Returns
        -------
        int
            Class id of the new class.

        Raises
        ------
        ValueError
            If a class is already named like the phrase.
        IndexError
            If the class or phrase does not exist.
        """
        self._require_phrase(class_index, phrase_index)
        new_index: int = self._current.vocabulary.promote_phrase(class_index, phrase_index, position)
        self._current.is_edited = True
        return new_index

    def move_reference_image(self, class_index: int, reference_image: ReferenceImage, target_class_index: int) -> None:
        """
        Move the boxes of one class on one reference image to another class.

        Parameters
        ----------
        class_index : int
            Class id the boxes belong to.
        reference_image : ReferenceImage
            Reference image of the boxes.
        target_class_index : int
            Class id to move the boxes to.

        Raises
        ------
        IndexError
            If a class does not exist.
        """
        self._require_class(class_index)
        self._require_class(target_class_index)
        class_names: tuple[str, ...] = self.class_names
        self._current.reference_board.move_reference_image(
            class_names[class_index], reference_image, class_names[target_class_index]
        )
        self._current.is_edited = True

    def add_reference_boxes(self, boxes: Sequence[ReferenceBox], image: Image.Image) -> None:
        """
        Add boxes drawn on one reference image.

        Parameters
        ----------
        boxes : Sequence[ReferenceBox]
            Boxes of existing classes on ``image``.
        image : Image.Image
            RGB pixels of the reference image.

        Raises
        ------
        ValueError
            If no box is given, a box lies outside the image or belongs to no class.
        """
        if not boxes:
            raise ValueError("Draw at least one box or use the whole image.")
        for box in boxes:
            if box.class_name not in self.class_names:
                raise ValueError(f"No class named '{box.class_name}'.")
        for box in boxes:
            self._current.reference_board.add(box, image)
        self._current.is_edited = True

    def remember_saved(self, task: RecognitionTask, name: str, saved: ClassSet) -> None:
        """
        Tie the classes of a task to the class set they were saved as.

        Parameters
        ----------
        task : RecognitionTask
            Task whose classes were saved.
        name : str
            Class set name.
        saved : ClassSet
            Classes written; classes changed since then count as edited.
        """
        classes: TaskClasses = self._task_classes[task]
        current: ClassSet = self.class_set_of(task)
        classes.class_set_name = name.strip()
        classes.is_edited = (current.classes, current.reference_boxes) != (saved.classes, saved.reference_boxes)

    def apply_class_set(self, class_set: ClassSet, source_name: str, class_set_name: str) -> None:
        """
        Replace every class and reference image with those of a class set.

        Parameters
        ----------
        class_set : ClassSet
            Classes read from a saved set or a file.
        source_name : str
            Name of the set or file for messages.
        class_set_name : str
            Saved set the classes now belong to; empty for a file.

        Raises
        ------
        ValueError
            If the class set lists no class.
        """
        if not class_set.classes:
            raise ValueError(f"Class set '{source_name}' lists no class.")
        self._replace_with(self._current, class_set)
        self._associate(class_set_name.strip())

    def apply_class_list(self, definitions: Sequence[ClassDefinition], source_name: str) -> None:
        """
        Replace every class with the classes of a list file, keeping the reference images of the classes it lists.

        Parameters
        ----------
        definitions : Sequence[ClassDefinition]
            Classes read from the file.
        source_name : str
            Name of the file for messages.

        Raises
        ------
        ValueError
            If the file lists no class.
        """
        if not definitions:
            raise ValueError(f"No classes found in {source_name}.")
        self._replace(definitions)
        self._associate("")

    def rename_class_set(self, name: str, new_name: str) -> None:
        """
        Rename a saved class set; the classes of every task stay tied to it under its new name.

        Parameters
        ----------
        name : str
            Current set name.
        new_name : str
            New set name.

        Raises
        ------
        ValueError
            If a name is not usable or the new name is taken.
        OSError
            If the file cannot be renamed.
        """
        self._class_set_store.rename_class_set(name, new_name)
        for classes in self._task_classes.values():
            if classes.class_set_name == name.strip():
                classes.class_set_name = new_name.strip()

    @property
    def _current(self) -> TaskClasses:
        return self._task_classes[self._settings.task]

    def _replace(self, definitions: Iterable[ClassDefinition]) -> None:
        self._replace_in(self._current, definitions)

    @classmethod
    def _replace_with(cls, classes: TaskClasses, class_set: ClassSet) -> None:
        classes.reference_board.replace(class_set.reference_boxes, class_set.reference_pixels)
        cls._replace_in(classes, class_set.classes)

    @staticmethod
    def _replace_in(classes: TaskClasses, definitions: Iterable[ClassDefinition]) -> None:
        classes.vocabulary.replace(definitions)
        classes.reference_board.retain_classes(classes.vocabulary.class_names)
        classes.picture_board.retain_classes(classes.vocabulary.class_names)

    def _associate(self, name: str) -> None:
        self._current.class_set_name = name
        self._current.is_edited = False

    def _require_class(self, class_index: int) -> None:
        if not 0 <= class_index < len(self._current.vocabulary):
            raise IndexError(f"class index must be in [0, {len(self._current.vocabulary)}). got {class_index}")

    def _require_phrase(self, class_index: int, phrase_index: int) -> None:
        self._require_class(class_index)
        phrase_count: int = len(self._current.vocabulary.classes[class_index].text_queries)
        if not 0 <= phrase_index < phrase_count:
            raise IndexError(f"phrase index must be in [0, {phrase_count}). got {phrase_index}")
