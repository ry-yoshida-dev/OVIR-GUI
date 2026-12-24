from enum import Enum


class RecognitionTask(Enum):
    """
    What a model recognizes in an image.

    Attributes
    ----------
    CLASSIFICATION : str
        Scores every class for the whole image.
    DETECTION : str
        Finds instances of the classes as boxes.
    SEGMENTATION : str
        Finds instances of the classes as masks with their boxes.
    """

    CLASSIFICATION = "classification"
    DETECTION = "detection"
    SEGMENTATION = "segmentation"

    @property
    def title(self) -> str:
        """
        Name shown to the user.

        Returns
        -------
        str
            E.g. ``"Detection"``.
        """
        match self:
            case RecognitionTask.CLASSIFICATION:
                return "Classification"
            case RecognitionTask.DETECTION:
                return "Detection"
            case RecognitionTask.SEGMENTATION:
                return "Segmentation"
