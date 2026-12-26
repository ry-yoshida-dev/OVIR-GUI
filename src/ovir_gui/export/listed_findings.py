import csv
import io
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import ClassVar

from ..media import FrameKey, MediaItem
from ..result_library import ResultCatalog, StoredResult
from ..results import Finding
from .finding_cells import FindingCells


class ListedFindingsWriter:
    """
    Writes the findings a result table lists, in display order, as CSV text.

    Columns are media, frame, seconds, class, matched prompt, best template of a classification, confidence, box
    corners, area and whether the finding is kept.
    """

    HEADER: ClassVar[tuple[str, ...]] = (
        "media",
        "frame",
        "seconds",
        "class",
        "matched_prompt",
        "best_template",
        "confidence",
        "x_min",
        "y_min",
        "x_max",
        "y_max",
        "area",
        "kept",
    )

    def __init__(self, catalog: ResultCatalog, media: Mapping[Path, MediaItem] | None = None) -> None:
        """
        Write findings of one catalog.

        Parameters
        ----------
        catalog : ResultCatalog
            Results the findings belong to.
        media : Mapping[Path, MediaItem] | None, optional
            Open media by path, giving frame times.
        """
        self._catalog: ResultCatalog = catalog
        self._media: Mapping[Path, MediaItem] = media or {}

    def write(self, findings: Sequence[tuple[FrameKey, int]]) -> bytes:
        """
        Build the table.

        Parameters
        ----------
        findings : Sequence[tuple[FrameKey, int]]
            Picture and finding index of every listed row.

        Returns
        -------
        bytes
            CSV text with a header in ``FindingCells.ENCODING``.

        Raises
        ------
        KeyError
            If a picture has no result.
        IndexError
            If a finding index is outside its result.
        """
        rows: list[tuple[str, ...]] = [self.HEADER]
        for frame_key, index in findings:
            stored: StoredResult | None = self._catalog.stored_of(frame_key)
            if stored is None:
                raise KeyError(f"{frame_key.label} has not been recognized.")
            if not 0 <= index < stored.result.candidate_count:
                raise IndexError(f"No finding {index} in {frame_key.label}.")
            finding: Finding = stored.result.finding_of(index)
            item: MediaItem | None = self._media.get(frame_key.path)
            seconds: float | None = None if item is None else item.seconds_at(frame_key)
            cells: FindingCells = FindingCells(frame_key, seconds, finding)
            rows.append(
                (
                    *cells.leading,
                    finding.matched_template or "",
                    cells.confidence,
                    *cells.corners,
                    cells.area,
                    "yes" if stored.is_accepted(index) else "no",
                )
            )
        buffer: io.StringIO = io.StringIO()
        csv.writer(buffer).writerows(rows)
        return buffer.getvalue().encode(FindingCells.ENCODING)
