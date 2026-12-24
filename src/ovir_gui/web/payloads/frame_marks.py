from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class FrameMarks:
    """
    What the timeline shows at one recognized frame.

    Attributes
    ----------
    class_names : tuple[str, ...]
        Classes the result reports, in order of appearance, whether or not any finding is kept.
    values : Mapping[str, float]
        Kept finding count per class, without the classes keeping none, or the score of every class for a
        classification.
    top_class : str | None
        Best kept class of a classification; ``None`` for instances.
    """

    class_names: tuple[str, ...]
    values: Mapping[str, float]
    top_class: str | None
