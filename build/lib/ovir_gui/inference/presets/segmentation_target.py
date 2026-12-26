from enum import Enum


class SegmentationTarget(Enum):
    """
    What a segmentation model segments on a picture.

    Attributes
    ----------
    ALL_MATCHES : str
        Every object the queries of the classes match.
    SINGLE_MATCH : str
        The one object each phrase refers to, e.g. ``"the dog on the left"``.
    EVERYTHING : str
        Every region of the picture, without reading the classes.
    """

    ALL_MATCHES = "all_matches"
    SINGLE_MATCH = "single_match"
    EVERYTHING = "everything"

    @property
    def title(self) -> str:
        """
        Name shown in the model settings.

        Returns
        -------
        str
            E.g. ``"All matching objects"``.
        """
        match self:
            case SegmentationTarget.ALL_MATCHES:
                return "All matching objects"
            case SegmentationTarget.SINGLE_MATCH:
                return "One object per prompt"
            case SegmentationTarget.EVERYTHING:
                return "Everything"
