import asyncio
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from weakref import WeakKeyDictionary

from ...data_types import JsonObject, JsonValue
from ...media import VideoInfo
from ...result_library import ResultCatalog, StoredResult
from ...results import Finding, FrameResult
from ...review import ReviewFilter
from ...vocabulary import ClassColors
from ...workspace import Workspace
from ..json_encoder import JsonEncoder
from .frame_marks import FrameMarks


class TimelineBuilder:
    """
    JSON document of the timeline of a video.

    It is built on another thread from the results as they are when asked. What a stored result shows is kept while the
    result lives and the review stays the same, so a video receiving more frames only reviews the new ones.
    """

    def __init__(self) -> None:
        """Start without any kept frame."""
        self._review_filter: ReviewFilter | None = None
        self._marks: WeakKeyDictionary[StoredResult, FrameMarks] = WeakKeyDictionary()

    async def timeline(self, workspace: Workspace, path: Path) -> bytes:
        """
        Kept findings of every class over the recognized frames of a video.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.
        path : Path
            Open video.

        Returns
        -------
        bytes
            JSON of the frame count, frame rate, recognized frames and, per class, the kept finding count (or the score
            for classification) at each recognized frame.

        Raises
        ------
        KeyError
            If the file is not open.
        ValueError
            If the file is not a video.
        """
        video: VideoInfo = workspace.media_item(path).video_info
        catalog: ResultCatalog | None = workspace.read_model.shown_catalog()
        frame_indices: list[int] = [] if catalog is None else catalog.frame_indices_of(path)
        results: tuple[StoredResult, ...] = () if catalog is None or not frame_indices else catalog.stored_in(path)
        review_filter: ReviewFilter = workspace.review.review_filter
        if review_filter != self._review_filter:
            # Replaced rather than emptied: a timeline of the earlier review may still be adding to the old one.
            self._review_filter = review_filter
            self._marks = WeakKeyDictionary()
        colors: dict[str, str] = workspace.workbench.class_colors()
        class_names: tuple[str, ...] = workspace.workbench.class_names
        document: JsonObject = {
            "path": str(path),
            "frame_count": video.frame_count,
            "fps": video.fps,
            "frame_step": workspace.sampling.frame_step,
            "frames": list[JsonValue](frame_indices),
        }
        marks: WeakKeyDictionary[StoredResult, FrameMarks] = self._marks
        return await asyncio.to_thread(
            lambda: JsonEncoder.encode(
                document | self._drawn(self._marks_of(results, review_filter, marks), class_names, colors)
            )
        )

    @classmethod
    def _marks_of(
        cls,
        results: Sequence[StoredResult],
        review_filter: ReviewFilter,
        known: WeakKeyDictionary[StoredResult, FrameMarks],
    ) -> list[FrameMarks]:
        marks: list[FrameMarks] = []
        for stored in results:
            frame: FrameMarks | None = known.get(stored)
            if frame is None:
                frame = cls._reviewed(stored, review_filter)
                known[stored] = frame
            marks.append(frame)
        return marks

    @staticmethod
    def _reviewed(stored: StoredResult, review_filter: ReviewFilter) -> FrameMarks:
        result: FrameResult = stored.result
        kept: frozenset[int] = stored.kept_indices(review_filter)
        kept_findings: list[Finding] = [
            finding for finding in review_filter.findings_of(result) if finding.index in kept
        ]
        if result.class_scores:
            return FrameMarks(
                class_names=result.class_names,
                values={score.class_name: score.score for score in result.class_scores},
                top_class=kept_findings[0].class_name if kept_findings else None,
            )
        counts: Counter[str] = Counter(finding.class_name for finding in kept_findings)
        return FrameMarks(
            class_names=result.class_names,
            values={class_name: float(count) for class_name, count in counts.items()},
            top_class=None,
        )

    @staticmethod
    def _drawn(marks: Sequence[FrameMarks], class_names: Sequence[str], colors: Mapping[str, str]) -> JsonObject:
        # Classes no longer in the list follow it in the order the results name them.
        names: dict[str, None] = dict.fromkeys(class_names)
        for frame in marks:
            names.update(dict.fromkeys(frame.class_names))
        return {
            "top_classes": [frame.top_class for frame in marks],
            "classes": [
                {
                    "name": name,
                    "color": colors.get(name, ClassColors.hex_of(index)),
                    "values": [frame.values.get(name, 0.0) for frame in marks],
                }
                for index, name in enumerate(names)
            ],
        }
