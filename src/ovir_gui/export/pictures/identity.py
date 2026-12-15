from enum import Enum


class PictureIdentity(Enum):
    """
    What a format refers to a picture by, deciding when two exported pictures clash.

    Attributes
    ----------
    PATH : str
        Whole path, so pictures never clash.
    FILE_NAME : str
        File name with its suffix.
    STEM : str
        File name without its suffix, e.g. for a label file per picture.
    """

    PATH = "path"
    FILE_NAME = "file_name"
    STEM = "stem"
