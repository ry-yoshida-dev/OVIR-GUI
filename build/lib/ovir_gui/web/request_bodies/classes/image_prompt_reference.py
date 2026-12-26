from pydantic import BaseModel


class ImagePromptReference(BaseModel):
    """
    One reference image of a class.

    Attributes
    ----------
    class_name : str
        Name of the class.
    name : str
        Name of the reference image.
    digest : str
        Pixel digest of the reference image.
    """

    class_name: str
    name: str
    digest: str
