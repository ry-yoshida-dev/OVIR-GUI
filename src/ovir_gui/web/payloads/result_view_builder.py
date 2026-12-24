import asyncio
from pathlib import Path

from ...data_types import JsonObject, JsonValue
from ...inference import MaskGenerationModel, ModelProfile
from ...media import FrameKey, MediaItem, VideoInfo
from ...result_library import ProfileSummary, ResultCatalog, StoredResult
from ...results import Finding, FrameResult, RecognizedInstance
from ...review import ClassThresholds, ReviewFilter
from ...vocabulary import ClassColors
from ...workspace import ResultChange, Workspace
from .frame_view import FrameView
from .frame_view_context import FrameViewContext
from .list_revision import ListRevision
from .listed_entry import ListedEntry
from .listed_picture import ListedPicture
from .result_table_shape import ResultTableShape
from .video_revisions import VideoRevisions


class ResultViewBuilder:
    """
    JSON documents of the stored results.

    These are the findings over a picture or a playing video, the result table, the timeline of a video and the profile
    list.

    Pictures are named by ``path`` and ``frame`` (``null`` for an image). Boxes and mask outlines are in pixels of the
    full upright picture.

    Documents of findings are built on another thread from what is gathered on the event loop, since tracing the mask
    outlines of a whole video or listing thousands of pictures takes long. The entry of each picture in the result
    table is kept and sent again while its stored result, its time, its prompt change and the review filter stay the
    same, so a table reloaded after every mini-batch of a long recognition only builds the pictures that changed, and
    only those are sent to a browser that holds the table from before. Likewise only the changed frames of a video are
    sent to a browser that holds the others.
    """

    def __init__(self, video_revisions: VideoRevisions) -> None:
        """
        Start without any kept entry.

        Parameters
        ----------
        video_revisions : VideoRevisions
            Revisions of the results of the open videos, shared with the media list.
        """
        self._video_revisions: VideoRevisions = video_revisions
        self._listed_entries: dict[FrameKey, ListedEntry] = {}
        self._results_lock: asyncio.Lock = asyncio.Lock()
        self._revision: ListRevision = ListRevision()
        self._shape: ResultTableShape | None = None

    async def frame(self, workspace: Workspace, path: Path, frame_index: int | None) -> JsonObject:
        """
        Describe the findings shown over one picture with the shown and the compared profile.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.
        path : Path
            Open file.
        frame_index : int | None
            Frame of a video.

        Returns
        -------
        JsonObject
            Picture size, the recognized frame whose result is shown, findings with mask outlines, class scores and
            the compared findings.

        Raises
        ------
        KeyError
            If the file is not open.
        """
        item: MediaItem = workspace.media_item(path)
        view: FrameView = FrameViewContext.of(workspace).view_of(item.key_at(frame_index))
        return await asyncio.to_thread(self._frame_of, view)

    async def video_frames(
        self,
        workspace: Workspace,
        path: Path,
        after_frame: int | None = None,
        until_frame: int | None = None,
        since: str | None = None,
    ) -> JsonObject:
        """
        Describe the findings of every recognized frame of a video, drawn over the video while it plays.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.
        path : Path
            Open video.
        after_frame : int | None, optional
            Only frames after this one, so a browser following a running recognition fetches what is new; from the
            first frame when absent.
        until_frame : int | None, optional
            Only frames up to this one; to the last frame when absent.
        since : str | None, optional
            Revision of the results the browser holds, to be sent only the frames changed since.

        Returns
        -------
        JsonObject
            The payload of ``frame`` for each recognized frame, in frame order, the revision of the results and the
            revision the frames follow (``null`` when they do not depend on the frames held).

        Raises
        ------
        KeyError
            If the file is not open.
        ValueError
            If the file is not a video.
        """
        item: MediaItem = workspace.media_item(path)
        item.require_video()
        context: FrameViewContext = FrameViewContext.of(workspace)
        catalog: ResultCatalog | None = context.shown_catalog
        revision: str = self._video_revisions.text_of(workspace, item)
        changed: list[int] | None = self._video_revisions.frames_changed_since(workspace, item, since)
        recognized: list[int] = [] if catalog is None else catalog.frame_indices_of(path)
        first_frame: int = -1 if after_frame is None else after_frame
        frame_indices: list[int] = [
            frame_index
            for frame_index in (recognized if changed is None else changed)
            if frame_index > first_frame and (until_frame is None or frame_index <= until_frame)
        ]
        views: list[FrameView] = [context.view_of(item.key_at(frame_index)) for frame_index in frame_indices]
        frames: list[JsonValue] = await asyncio.to_thread(lambda: [self._frame_of(view) for view in views])
        return {
            "path": str(path),
            "revision": revision,
            "since": None if changed is None else since,
            "frames": frames,
        }

    async def results(self, workspace: Workspace, since: str | None = None) -> JsonObject:
        """
        Every recognized picture of the open media with its findings, for the result table.

        Each document carries a revision. Given the revision of the document a browser holds, only the pictures built
        since are sent, as long as the profile, the task and the open media are the same and no picture has left the
        table; otherwise, or for a revision of another run of the server, every picture is sent.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.
        since : str | None, optional
            Revision of the document the browser holds.

        Returns
        -------
        JsonObject
            Profile key, task, revision, the revision the pictures follow (``null`` when they are all of them), the
            open files in list order (``null`` with only the changed pictures) and the pictures in media and frame
            order, each with its full upright size. A classified picture carries every class score from best to worst,
            each telling whether it reaches the minimum of its class.
        """
        async with self._results_lock:
            catalog: ResultCatalog | None = workspace.read_model.shown_catalog()
            profile: ModelProfile | None = workspace.shown_profile
            review_filter: ReviewFilter = workspace.review.review_filter
            listed: list[ListedPicture] = [] if catalog is None or profile is None else self._listed(workspace, catalog)
            paths: tuple[Path, ...] = tuple(item.path for item in workspace.media)
            shape: ResultTableShape = ResultTableShape(
                None if profile is None or catalog is None else profile.key,
                workspace.task.value if profile is None or catalog is None else profile.task.value,
                paths,
            )
            changed: list[ListedPicture] = [picture for picture in listed if not self._is_kept(picture, review_filter)]
            is_any_left: bool = not self._listed_entries.keys() <= {picture.frame_key for picture in listed}
            self._revision.advance(bool(changed), is_any_left or shape != self._shape)
            self._shape = shape
            built: list[JsonObject] = await asyncio.to_thread(
                lambda: [self._listed_picture(picture, review_filter) for picture in changed]
            )
            entries: dict[FrameKey, ListedEntry] = {
                picture.frame_key: entry
                for picture in listed
                if (entry := self._listed_entries.get(picture.frame_key)) is not None
            }
            entries.update(
                (picture.frame_key, ListedEntry(picture, review_filter, document, self._revision.generation))
                for picture, document in zip(changed, built, strict=True)
            )
            self._listed_entries = {picture.frame_key: entries[picture.frame_key] for picture in listed}
            base: int | None = self._revision.base_generation(since)
            pictures: list[JsonValue] = [
                entry.document for entry in self._listed_entries.values() if base is None or entry.generation > base
            ]
            return {
                "profile_key": shape.profile_key,
                "task": shape.task,
                "revision": self._revision.text,
                "since": None if base is None else since,
                "paths": [str(path) for path in paths] if base is None else None,
                "pictures": pictures,
            }

    @staticmethod
    def _listed(workspace: Workspace, catalog: ResultCatalog) -> list[ListedPicture]:
        profile: ModelProfile | None = workspace.shown_profile
        assert profile is not None
        recognized: tuple[FrameKey, ...] = workspace.read_model.recognized_keys(catalog)
        outdated: dict[FrameKey, ResultChange] = workspace.read_model.outdated_keys(profile, recognized)
        listed: list[ListedPicture] = []
        for frame_key in recognized:
            stored: StoredResult | None = catalog.stored_of(frame_key)
            if stored is None:
                continue
            seconds: float | None = workspace.media_item(frame_key.path).seconds_at(frame_key)
            listed.append(ListedPicture(frame_key, stored, seconds, outdated.get(frame_key)))
        return listed

    def _is_kept(self, picture: ListedPicture, review_filter: ReviewFilter) -> bool:
        entry: ListedEntry | None = self._listed_entries.get(picture.frame_key)
        return entry is not None and entry.picture == picture and entry.review_filter == review_filter

    @staticmethod
    def timeline(workspace: Workspace, path: Path) -> JsonObject:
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
        JsonObject
            Frame count, frame rate, recognized frames and, per class, the kept finding count (or the score for
            classification) at each recognized frame.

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
        review_filter: ReviewFilter = workspace.review.review_filter
        colors: dict[str, str] = workspace.workbench.class_colors()
        names: list[str] = list(workspace.workbench.class_names)
        values: dict[str, list[float]] = {name: [0.0] * len(frame_indices) for name in names}
        top_classes: list[JsonValue] = []
        for position, frame_index in enumerate(frame_indices):
            stored: StoredResult | None = None if catalog is None else catalog.stored_of(FrameKey(path, frame_index))
            if stored is None:
                top_classes.append(None)
                continue
            result: FrameResult = stored.result
            for name in result.class_names:
                if name not in values:
                    names.append(name)
                    values[name] = [0.0] * len(frame_indices)
            kept: frozenset[int] = stored.kept_indices(review_filter)
            listed: tuple[Finding, ...] = review_filter.findings_of(result)
            if result.class_scores:
                for score in result.class_scores:
                    values[score.class_name][position] = score.score
                top_classes.append(next((finding.class_name for finding in listed if finding.index in kept), None))
                continue
            top_classes.append(None)
            for finding in listed:
                if finding.index in kept:
                    values[finding.class_name][position] += 1.0
        return {
            "path": str(path),
            "frame_count": video.frame_count,
            "fps": video.fps,
            "frame_step": workspace.sampling.frame_step,
            "frames": list[JsonValue](frame_indices),
            "top_classes": top_classes,
            "classes": [
                {
                    "name": name,
                    "color": colors.get(name, ClassColors.hex_of(index)),
                    "values": list[JsonValue](values[name]),
                }
                for index, name in enumerate(names)
            ],
        }

    @staticmethod
    def profile(summary: ProfileSummary) -> JsonObject:
        """
        One stored profile of the current task with its progress over the open media.

        Parameters
        ----------
        summary : ProfileSummary
            Profile with its counts.

        Returns
        -------
        JsonObject
            Key, model, options and counts.
        """
        profile: ModelProfile = summary.profile
        return {
            "key": profile.key,
            "task": profile.task.value,
            "backend": profile.backend,
            "model_name": profile.model_name,
            "weights_path": profile.weights_path,
            "device": profile.device,
            "precision": profile.precision,
            "options": [{"name": option.name, "value": option.value} for option in profile.options],
            "options_text": profile.options_text,
            "file_count": summary.file_count,
            "done_file_count": summary.done_file_count,
            "expected_frame_count": summary.expected_frame_count,
            "recognized_frame_count": summary.recognized_frame_count,
            "outdated_count": summary.outdated_count,
            "finding_count": summary.finding_count,
            "median_inference_seconds": summary.median_inference_seconds,
        }

    @classmethod
    def _listed_picture(cls, picture: ListedPicture, review_filter: ReviewFilter) -> JsonObject:
        thresholds: ClassThresholds = review_filter.thresholds
        result: FrameResult = picture.stored.result
        return {
            "path": str(picture.frame_key.path),
            "name": picture.frame_key.path.name,
            "frame": picture.frame_key.frame_index,
            "seconds": picture.seconds,
            "width": result.image_size.width,
            "height": result.image_size.height,
            "outdated": None if picture.change is None else picture.change.description,
            "is_file_changed": picture.change is not None and picture.change.is_file_changed,
            "scores": [
                {
                    "class_name": score.class_name,
                    "score": score.score,
                    "is_reaching_minimum": thresholds.is_reaching_minimum(
                        score.class_name, score.matched_prompt, score.score
                    ),
                }
                for score in result.ranked_scores
            ],
            "findings": cls._finding_entries(picture.stored, review_filter),
        }

    @classmethod
    def _frame_of(cls, view: FrameView) -> JsonObject:
        stored: StoredResult | None = view.stored
        change: ResultChange | None = view.change
        compared_result: FrameResult | None = view.compared_result
        return {
            "path": str(view.frame_key.path),
            "frame": view.frame_key.frame_index,
            "task": view.task.value,
            "result_frame": None if view.displayed_key is None else view.displayed_key.frame_index,
            "is_recognized": stored is not None,
            "is_exact": view.displayed_key == view.frame_key,
            "outdated": None if change is None or change.is_unchanged else change.description,
            "findings": [] if stored is None else cls._frame_findings(stored, view.review_filter),
            "scores": []
            if stored is None
            else [
                {
                    "class_name": score.class_name,
                    "score": score.score,
                    "logit": score.logit,
                    "similarity": score.similarity,
                    "matched_prompt": score.matched_prompt,
                    "matched_template": score.matched_template,
                }
                for score in stored.result.ranked_scores
            ],
            "compared": None
            if view.compared_profile is None or compared_result is None
            else {
                "model_name": view.compared_profile.label,
                "findings": [
                    cls._instance_entry(index, instance, True, True)
                    for index, instance in enumerate(compared_result.instances)
                ],
                "top_class": compared_result.ranked_scores[0].class_name if compared_result.class_scores else None,
            },
        }

    @classmethod
    def _frame_findings(cls, stored: StoredResult, review_filter: ReviewFilter) -> list[JsonValue]:
        if stored.result.class_scores:
            return cls._finding_entries(stored, review_filter)
        passing: frozenset[int] = review_filter.passing_indices_of(stored.result)
        return [
            cls._instance_entry(
                index,
                instance,
                stored.is_accepted(index),
                index in passing,
            )
            for index, instance in enumerate(stored.result.instances)
        ]

    @staticmethod
    def _instance_entry(index: int, instance: RecognizedInstance, is_accepted: bool, is_passing: bool) -> JsonObject:
        polygons: list[JsonValue] = (
            []
            if instance.mask is None
            else [[coordinate for point in polygon for coordinate in point] for polygon in instance.mask.polygons()]
        )
        return {
            "index": index,
            "class_name": instance.class_name,
            "matched_prompt": instance.matched_prompt,
            "matched_template": None,
            "confidence": instance.confidence,
            "box": list[JsonValue](instance.box.xyxy),
            "area": instance.area,
            "is_accepted": is_accepted,
            "is_passing": is_passing,
            "polygons": polygons,
            "color": ClassColors.hex_of(index)
            if instance.class_name == MaskGenerationModel.REGION_CLASS_NAME
            and instance.matched_prompt == MaskGenerationModel.PROMPT_LABEL
            else None,
        }

    @classmethod
    def _finding_entries(cls, stored: StoredResult, review_filter: ReviewFilter) -> list[JsonValue]:
        findings: tuple[Finding, ...] = review_filter.findings_of(stored.result)
        passing: frozenset[int] = review_filter.passing_indices(findings)
        return [cls._finding_entry(finding, stored, finding.index in passing) for finding in findings]

    @staticmethod
    def _finding_entry(finding: Finding, stored: StoredResult, is_passing: bool) -> JsonObject:
        return {
            "index": finding.index,
            "class_name": finding.class_name,
            "matched_prompt": finding.matched_prompt,
            "matched_template": finding.matched_template,
            "confidence": finding.confidence,
            "box": None if finding.box is None else list[JsonValue](finding.box.xyxy),
            "area": finding.area,
            "similarity": finding.similarity,
            "is_accepted": stored.is_accepted(finding.index),
            "is_passing": is_passing,
        }
