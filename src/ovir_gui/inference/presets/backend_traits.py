from dataclasses import dataclass


@dataclass(frozen=True)
class BackendTraits:
    """
    Options a backend offers in the model settings.

    Attributes
    ----------
    image_poolings : tuple[str, ...]
        Image poolings of a classifier family, sorted; empty for the other tasks.
    is_box_prompted : bool
        Whether a segmenter masks the boxes of a detector.
    """

    image_poolings: tuple[str, ...]
    is_box_prompted: bool
