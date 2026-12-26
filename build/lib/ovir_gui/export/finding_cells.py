from dataclasses import dataclass
from typing import ClassVar

from ..media import FrameKey
from ..results import Finding


@dataclass(frozen=True)
class FindingCells:
    """
    Text of the cells that describe one finding in every exported CSV table.

    Every table writes them the same way: the confidence with six decimals, box corners with two, the area as whole
    pixels, and an empty cell for a value the finding lacks. The files are written in ``ENCODING``, whose byte order
    mark tells Excel that they are UTF-8.

    Attributes
    ----------
    frame_key : FrameKey
        Picture of the finding.
    seconds : float | None
        Time of the picture in its video; ``None`` for an image.
    finding : Finding
        Finding described.
    """

    ENCODING: ClassVar[str] = "utf-8-sig"

    frame_key: FrameKey
    seconds: float | None
    finding: Finding

    @staticmethod
    def picture(frame_key: FrameKey, seconds: float | None) -> tuple[str, str, str]:
        """
        Cells naming a picture.

        Parameters
        ----------
        frame_key : FrameKey
            Image or video frame.
        seconds : float | None
            Time of the picture in its video; ``None`` for an image.

        Returns
        -------
        tuple[str, str, str]
            Media path, frame index and seconds with three decimals; the last two are empty for an image.
        """
        return (
            str(frame_key.path),
            "" if frame_key.frame_index is None else str(frame_key.frame_index),
            "" if seconds is None else f"{seconds:.3f}",
        )

    @property
    def leading(self) -> tuple[str, ...]:
        """
        Cells naming the picture and the class of the finding.

        Returns
        -------
        tuple[str, ...]
            Media, frame, seconds, class and matched prompt.
        """
        return (
            *self.picture(self.frame_key, self.seconds),
            self.finding.class_name,
            "" if self.finding.matched_prompt is None else self.finding.matched_prompt,
        )

    @property
    def confidence(self) -> str:
        """
        Cell of the confidence.

        Returns
        -------
        str
            Confidence with six decimals.
        """
        return f"{self.finding.confidence:.6f}"

    @property
    def corners(self) -> tuple[str, str, str, str]:
        """
        Cells of the box corners.

        Returns
        -------
        tuple[str, str, str, str]
            ``x_min``, ``y_min``, ``x_max`` and ``y_max`` with two decimals; empty for a finding without a box.
        """
        if self.finding.box is None:
            return ("", "", "", "")
        x_min, y_min, x_max, y_max = self.finding.box.xyxy
        return (f"{x_min:.2f}", f"{y_min:.2f}", f"{x_max:.2f}", f"{y_max:.2f}")

    @property
    def area(self) -> str:
        """
        Cell of the area.

        Returns
        -------
        str
            Area in whole pixels; empty for a finding without one.
        """
        return "" if self.finding.area is None else f"{self.finding.area:.0f}"
