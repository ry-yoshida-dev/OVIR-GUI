from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StagedOutput:
    """
    Output directory whose files are written elsewhere, as for a preview that must not touch it.

    Attributes
    ----------
    output_directory : Path
        Directory the export names its files in.
    staging_directory : Path
        Existing directory receiving them instead.
    """

    output_directory: Path
    staging_directory: Path

    def place_of(self, path: Path) -> Path:
        """
        Where a file or folder of the export is written.

        Parameters
        ----------
        path : Path
            Path as the export names it.

        Returns
        -------
        Path
            The same place below the staging directory; a path outside the output directory stays.
        """
        if path.is_relative_to(self.staging_directory) or not path.is_relative_to(self.output_directory):
            return path
        return self.staging_directory / path.relative_to(self.output_directory)
