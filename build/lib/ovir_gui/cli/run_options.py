from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunOptions:
    """
    What ``ovir-gui run`` asks to recognize and export without the web server.

    Task, format and device are kept as the values written on the command line, so the ``cli`` package imports
    nothing heavy; the batch run turns them into their types and reports values that do not fit together.

    Attributes
    ----------
    paths : tuple[Path, ...]
        Images, videos or directories to recognize.
    output_directory : Path
        Directory receiving the exported files.
    data_directory : Path
        Data directory of the GUI whose saved settings are reused; it is only read.
    export_format : str
        Value of the export format, e.g. ``"coco"``.
    task : str | None
        Value of the task; the task last chosen in the GUI when ``None``.
    preset : tuple[str, str] | None
        Model family and preset name; the model last chosen for the task in the GUI when ``None``.
    class_names : tuple[str, ...]
        Classes queried by their own names; empty to take the classes from elsewhere.
    classes_file : Path | None
        Class list (``.txt``) or class set (``.ovirset``) file to read the classes from.
    class_set_name : str | None
        Class set saved in the data directory to read the classes from.
    frame_step : int | None
        Distance between the recognized frames of videos; the GUI's choice for the task when ``None``.
    device : str | None
        Value of the compute device; the GUI's choice for the model when ``None``.
    minimum_confidence : float | None
        Minimum confidence of every class, replacing the class minimums of the GUI; theirs when ``None``.
    is_saved_settings_used : bool
        Whether the settings saved by the GUI are the starting point; otherwise the defaults are.
    is_confidence_included : bool
        Whether confidences are written by formats holding them.
    is_annotated_image_saved : bool
        Whether every exported picture is also saved with its findings drawn.
    is_annotated_video_saved : bool
        Whether every exported video is also saved with its findings drawn.
    """

    paths: tuple[Path, ...]
    output_directory: Path
    data_directory: Path
    export_format: str
    task: str | None = None
    preset: tuple[str, str] | None = None
    class_names: tuple[str, ...] = ()
    classes_file: Path | None = None
    class_set_name: str | None = None
    frame_step: int | None = None
    device: str | None = None
    minimum_confidence: float | None = None
    is_saved_settings_used: bool = True
    is_confidence_included: bool = True
    is_annotated_image_saved: bool = False
    is_annotated_video_saved: bool = False
