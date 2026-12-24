from pydantic import BaseModel


class ExemplarRemovalBody(BaseModel):
    """
    Exemplar box to remove from a picture.

    Attributes
    ----------
    path : str
        Open image or video.
    frame : int | None
        Frame of a video; ``None`` for an image.
    exemplar_id : int
        Id of the box.
    """

    path: str
    frame: int | None = None
    exemplar_id: int
