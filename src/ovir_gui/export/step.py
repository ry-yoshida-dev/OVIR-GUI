from dataclasses import dataclass


@dataclass(frozen=True)
class ExportStep:
    """
    What an export is doing at one moment.

    Attributes
    ----------
    title : str
        Stage, e.g. ``Copying`` or ``Drawing frame``.
    processed_count : int | None
        Pictures or frames of the stage done so far; ``None`` when the stage is not counted.
    total_count : int | None
        Pictures or frames of the stage; ``None`` when the stage is not counted.
    """

    title: str
    processed_count: int | None
    total_count: int | None
