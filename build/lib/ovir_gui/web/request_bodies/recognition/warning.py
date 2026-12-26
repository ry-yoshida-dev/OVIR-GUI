from pydantic import BaseModel


class WarningBody(BaseModel):
    """
    Warning the user has read.

    Attributes
    ----------
    serial : int
        Number of the warning.
    """

    serial: int
