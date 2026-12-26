from pydantic import BaseModel


class ModelUnloadingBody(BaseModel):
    """
    When the loaded model is unloaded.

    Attributes
    ----------
    idle_minutes : int | None
        Minutes without inference before unloading, one of the offered choices; ``None`` keeps the model loaded.
    """

    idle_minutes: int | None
