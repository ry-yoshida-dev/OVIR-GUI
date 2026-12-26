from dataclasses import dataclass


@dataclass(frozen=True)
class EmbeddingLabel:
    """
    What one text vector of a class stands for.

    It is a phrase filled into one text template, a reference image, or a group of them merged by the aggregation steps
    on text vectors.

    Attributes
    ----------
    class_index : int
        Class the vector belongs to.
    prompt_index : int | None
        Position of its phrase or reference image in ``LogitLayout.prompt_labels``; ``None`` once the prompts of its
        class were merged.
    template : str | None
        Text template the phrase was filled into, ``"{}"`` for the phrase as written; ``None`` for a reference image
        and once the templates were merged.
    """

    class_index: int
    prompt_index: int | None
    template: str | None
