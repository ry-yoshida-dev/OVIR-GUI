from dataclasses import dataclass

from ...media import FrameKey


@dataclass(frozen=True)
class FailedPicture:
    """
    Picture a job left out because the model failed on it.

    Attributes
    ----------
    frame_key : FrameKey
        Picture without a result.
    reason : str
        Type and message of the error.
    """

    frame_key: FrameKey
    reason: str

    @property
    def text(self) -> str:
        """
        Picture and reason in one line.

        Returns
        -------
        str
            E.g. ``street.png: RuntimeError: shapes do not match``.
        """
        return f"{self.frame_key.label}: {self.reason}"
