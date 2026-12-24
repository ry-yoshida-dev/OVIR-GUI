from pydantic import BaseModel


class MissingFilesBody(BaseModel):
    """
    Missing files whose results are deleted.

    Attributes
    ----------
    serial : int
        Number of the search that found the files the user confirmed.
    """

    serial: int
