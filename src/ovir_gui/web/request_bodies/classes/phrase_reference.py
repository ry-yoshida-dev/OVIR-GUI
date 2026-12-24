from pydantic import BaseModel


class PhraseReference(BaseModel):
    """
    One phrase of a class.

    Attributes
    ----------
    class_name : str
        Name of the class.
    phrase : str
        Phrase as listed.
    """

    class_name: str
    phrase: str
