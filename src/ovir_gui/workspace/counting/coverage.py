from dataclasses import dataclass


@dataclass(frozen=True)
class FileCoverage:
    """
    How many expected pictures of one file a profile covers.

    Attributes
    ----------
    expected_count : int
        Pictures of the file that are recognized: 1 for an image, the sampled frames of a video.
    recognized_count : int
        Expected pictures with an up-to-date result.
    outdated_count : int
        Expected pictures recognized with other classes or drawings, or before their file was replaced.
    failed_count : int
        Expected pictures without a result that could not be read or that the model failed on.
    is_file_changed : bool
        Whether some results are from before the file was replaced.
    """

    expected_count: int
    recognized_count: int
    outdated_count: int
    failed_count: int
    is_file_changed: bool = False

    @property
    def stored_count(self) -> int:
        """
        Expected pictures with a result, up to date or not.

        Returns
        -------
        int
            Recognized and outdated pictures.
        """
        return self.recognized_count + self.outdated_count
