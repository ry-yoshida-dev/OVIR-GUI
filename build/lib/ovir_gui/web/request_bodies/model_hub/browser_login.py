from pydantic import BaseModel


class BrowserLoginBody(BaseModel):
    """
    Browser login to wait for.

    Attributes
    ----------
    user_code : str
        Code the login was started with.
    """

    user_code: str
