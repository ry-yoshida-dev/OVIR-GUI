from pydantic import BaseModel


class ResultDocumentBody(BaseModel):
    """
    Files whose recognized objects are described.

    Attributes
    ----------
    paths : list[str] | None
        Open files on the server, none when empty; ``None`` describes every open file.
    """

    paths: list[str] | None
