from pydantic import BaseModel


class TokenBody(BaseModel):
    """
    Access token the user pasted to log in to Hugging Face.

    Attributes
    ----------
    token : str
        Access token created on the Hugging Face website.
    """

    token: str
