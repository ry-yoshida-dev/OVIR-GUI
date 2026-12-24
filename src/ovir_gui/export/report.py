from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExportReport:
    """
    What an export wrote.

    Attributes
    ----------
    format_name : str
        Name of the format.
    output_directory : Path
        Directory written to.
    picture_count : int
        Exported pictures.
    skipped_count : int
        Pictures left out of the format or of the annotated media because they could not be read.
    finding_count : int
        Exported findings.
    written_paths : tuple[Path, ...]
        Every file written.
    annotated_count : int | None
        Pictures and videos saved with findings drawn; ``None`` when not asked for.
    outdated_removed_count : int
        Files of earlier exports removed because their picture is now sorted into another class.
    outdated_kept_count : int
        Such files kept because they were changed since or could not be removed.
    """

    format_name: str
    output_directory: Path
    picture_count: int
    skipped_count: int
    finding_count: int
    written_paths: tuple[Path, ...]
    annotated_count: int | None
    outdated_removed_count: int
    outdated_kept_count: int

    @property
    def file_count(self) -> int:
        """
        Number of written files.

        Returns
        -------
        int
            Length of ``written_paths``.
        """
        return len(self.written_paths)
