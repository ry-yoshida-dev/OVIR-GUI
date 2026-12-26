from dataclasses import dataclass

from ...prompting import PicturePrompts
from ...vocabulary import ClassDefinition
from .state import ClassState


@dataclass
class ClassChange:
    """
    One edit of the classes of a task, with what undoing and redoing it brings back.

    The drawings are edited on their own as well, so only those of the classes that went with the edit are kept, and
    the others stay as they are when the edit is undone.

    Attributes
    ----------
    description : str
        What the edit did, such as ``removing the class 'car'``.
    before : ClassState
        Classes before the edit.
    after : ClassState
        Classes after the edit.
    dropped_drawings : PicturePrompts
        Drawings dropped with their classes by the last step over this edit, whether made, undone or redone.
    renamed : tuple[ClassDefinition, ClassDefinition] | None
        The class before and after the edit when the edit renamed it, so what is kept by class name follows.
    """

    description: str
    before: ClassState
    after: ClassState
    dropped_drawings: PicturePrompts
    renamed: tuple[ClassDefinition, ClassDefinition] | None = None
