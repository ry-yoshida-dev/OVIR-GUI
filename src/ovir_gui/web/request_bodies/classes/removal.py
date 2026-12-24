from pydantic import BaseModel

from .image_prompt_reference import ImagePromptReference
from .phrase_reference import PhraseReference


class RemoveClassesBody(BaseModel):
    """
    Classes, phrases and reference images removed at once.

    They are told by name, as their positions move when a removal sent just before is carried out.

    Attributes
    ----------
    class_names : list[str]
        Classes to remove.
    phrases : list[PhraseReference]
        Phrases to remove.
    references : list[ImagePromptReference]
        Reference images to remove.
    """

    class_names: list[str]
    phrases: list[PhraseReference]
    references: list[ImagePromptReference]
