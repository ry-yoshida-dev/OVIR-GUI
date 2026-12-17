import asyncio
from pathlib import Path

from ...data_types import JsonObject, JsonValue
from ...inference import MaskGenerationModel, ModelProfile
from ...media import FrameKey, MediaItem, VideoInfo
from ...prompting import PromptChange
from ...result_library import ProfileSummary, ResultCatalog, StoredResult
from ...results import Finding, FrameResult, RecognizedInstance
from ...review import ClassThresholds, ReviewFilter
from ...vocabulary import ClassColors
from ...workspace import Workspace
from .frame_view import FrameView
from .frame_view_context import FrameViewContext
from .listed_picture import ListedPicture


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
    same, so a table reloaded after every mini-batch of a long recognition only builds the pictures that changed.
    """

    def __init__(self) -> None:
        self._listed_entries: dict[FrameKey, tuple[ListedPicture, ReviewFilter, JsonObject]] = {}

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
        self, workspace: Workspace, path: Path, after_frame: int | None = None, until_frame: int | None = None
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

        Returns
        -------
        JsonObject
            The payload of ``frame`` for each recognized frame, in frame order.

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
        frame_indices: list[int] = [] if catalog is None else catalog.frame_indices_of(path)
        first_frame: int = -1 if after_frame is None else after_frame
        frame_indices = [
            frame_index
            for frame_index in frame_indices
            if frame_index > first_frame and (until_frame is None or frame_index <= until_frame)
        ]
        views: list[FrameView] = [context.view_of(item.key_at(frame_index)) for frame_index in frame_indices]
        frames: list[JsonValue] = await asyncio.to_thread(lambda: [self._frame_of(view) for view in views])
        return {"path": str(path), "frames": frames}

    async def results(self, workspace: Workspace) -> JsonObject:
        """
        Every recognized picture of the open media with its findings, for the result table.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.

        Returns
        -------
        JsonObject
            Profile key, task and pictures in media and frame order, each with its full upright size. A classified
            picture carries every class score from best to worst, each telling whether it reaches the minimum of its
            class.
        """
        catalog: ResultCatalog | None = workspace.read_model.shown_catalog()
        profile: ModelProfile | None = workspace.shown_profile
        if catalog is None or profile is None:
            return {"profile_key": None, "task": workspace.task.value, "pictures": []}
        review_filter: ReviewFilter = workspace.review.review_filter
        recognized: tuple[FrameKey, ...] = workspace.read_model.recognized_keys(catalog)
        outdated: dict[FrameKey, PromptChange] = workspace.read_model.outdated_keys(profile, recognized)
        listed: list[ListedPicture] = []
        for frame_key in recognized:
            stored: StoredResult | None = catalog.stored_of(frame_key)
            if stored is None:
                continue
            seconds: float | None = workspace.media_item(frame_key.path).seconds_at(frame_key)
            listed.append(ListedPicture(frame_key, stored, seconds, outdated.get(frame_key)))
        kept: dict[FrameKey, JsonObject] = {}
        for picture in listed:
            cached: tuple[ListedPicture, ReviewFilter, JsonObject] | None = self._listed_entries.get(picture.frame_key)
            if cached is not None and cached[0] == picture and cached[1] == review_filter:
                kept[picture.frame_key] = cached[2]
        changed: list[ListedPicture] = [picture for picture in listed if picture.frame_key not in kept]
        built: list[JsonObject] = await asyncio.to_thread(
            lambda: [self._listed_picture(picture, review_filter) for picture in changed]
        )
        kept.update((picture.frame_key, entry) for picture, entry in zip(changed, built, strict=True))
        self._listed_entries = {
            picture.frame_key: (picture, review_filter, kept[picture.frame_key]) for picture in listed
        }
        pictures: list[JsonValue] = [kept[picture.frame_key] for picture in listed]
        return {"profile_key": profile.key, "task": profile.task.value, "pictures": pictures}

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
        change: PromptChange | None = view.change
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
