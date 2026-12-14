from pydantic import BaseModel


class PresetBody(BaseModel):
    """
    Preset of the current task chosen with its own values.

    Attributes
    ----------
    family : str
        Model family.
    preset_name : str
        Preset name within the family.
    """

    family: str
    preset_name: str
