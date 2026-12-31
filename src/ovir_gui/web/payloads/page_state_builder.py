import asyncio
import logging
from collections.abc import Mapping
from pathlib import Path

from ...data_types import ImageSize, JsonObject, JsonValue
from ...export import ExportReport
from ...inference import ClassificationModel, ModelProfile, RecognitionModel
from ...media import FrameKey, InferenceMode, MediaItem, MediaKind
from ...prompting import FramePrompt, ObjectMark, PicturePrompts
from ...results import LabelMode, RecognitionTask
from ...review import DuplicateSuppression
from ...storage import ClassThresholdStore
from ...workspace import ExportActivity, ExportCoordinator, MediaStatus, RunProgress, StatusMessage, Workspace
from ..previews.cache import PicturePreviewCache
from ..previews.file_versions import FileVersions
from ..previews.picture_info import PictureInfo
from .class_view_builder import ClassViewBuilder
from .marked_object import MarkedObject
from .model_panel_builder import ModelPanelBuilder
from .result_view_builder import ResultViewBuilder
from .revised_entries import RevisedEntries
from .shown_file import ShownFile
from .video_revisions import VideoRevisions

LOGGER: logging.Logger = logging.getLogger(__name__)


class PageStateBuilder:
    """
    JSON document of everything the page shows except result lists.

    It holds the open media, the shown picture with its drawings, task and model settings, profiles, classes, review
    settings, progress and status. A browser that holds the media list of a revision is sent only the files whose entry
    changed since, so that a recognition of thousands of images does not send all of them every second.
    """

    def __init__(
        self,
        preview_cache: PicturePreviewCache,
        model_panel: ModelPanelBuilder,
        class_views: ClassViewBuilder,
        result_views: ResultViewBuilder,
        video_revisions: VideoRevisions,
    ) -> None:
        """
        Combine the builders of the parts of the page.

        Parameters
        ----------
        preview_cache : PicturePreviewCache
            Cache reading image sizes and versions.
        model_panel : ModelPanelBuilder
            Builder of the model settings.
        class_views : ClassViewBuilder
            Builder of the classes and review settings.
        result_views : ResultViewBuilder
            Builder of the profile list.
        video_revisions : VideoRevisions
            Revisions of the results of the open videos.
        """
        self._preview_cache: PicturePreviewCache = preview_cache
        self._model_panel: ModelPanelBuilder = model_panel
        self._class_views: ClassViewBuilder = class_views
        self._result_views: ResultViewBuilder = result_views
        self._video_revisions: VideoRevisions = video_revisions
        self._media_entries: RevisedEntries = RevisedEntries()
        self._file_versions: FileVersions = FileVersions()
        self._counting_lock: asyncio.Lock = asyncio.Lock()

    async def state(self, workspace: Workspace, media_since: str | None = None) -> JsonObject:
        """
        Describe everything the page shows except result lists.

        The workspace is read at one moment on the event loop, once the versions of the open files have been read, the
        file of the shown picture has been inspected and the kept findings have been counted on other threads; a file
        opened meanwhile has no version until the next state.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.
        media_since : str | None, optional
            Revision of the media list the browser holds.

        Returns
        -------
        JsonObject
            Media, the revision of their list and the revision the media follow (``null`` when they are every open
            file; otherwise only the files whose entry changed, in a list of the same files in the same order), shown
            picture, task, model settings, profiles, classes, minimums and status.
        """
        versions: Mapping[Path, str | None] = await asyncio.to_thread(
            self._file_versions.versions_of, [item.path for item in workspace.media]
        )
        drawn_sizes: Mapping[Path, ImageSize] = await self._drawn_sizes(workspace)
        # Counted first: the shown file must be the one shown when the workspace is read.
        await self._count_kept_findings(workspace)
        shown_file: ShownFile | None = await self._inspected_shown_file(workspace)
        statuses: dict[Path, MediaStatus] = workspace.read_model.media_statuses()
        background_key: FrameKey | None = workspace.jobs.background_key
        compared: ModelProfile | None = workspace.compared_profile
        shown: ModelProfile | None = workspace.shown_profile
        warning: StatusMessage | None = workspace.notifier.warning
        self._video_revisions.forget_except({item.path for item in workspace.media})
        self._media_entries.update(
            [
                (
                    str(item.path),
                    self._media_entry(
                        item,
                        statuses[item.path],
                        versions.get(item.path),
                        self._video_revisions.text_of(workspace, item) if item.is_video else None,
                    ),
                )
                for item in workspace.media
            ]
        )
        followed: str | None
        media: list[JsonObject]
        followed, media = self._media_entries.since(media_since)
        return {
            "media": list[JsonValue](media),
            "media_revision": self._media_entries.revision,
            "media_since": followed,
            "current": None if shown_file is None else self._current(workspace, shown_file),
            "picture_prompt": self._picture_prompt(workspace),
            "background_key": None if background_key is None else self._key(background_key),
            "task": self._task(workspace),
            "model": self._model_panel.model(workspace),
            "profiles": [self._result_views.profile(summary) for summary in workspace.read_model.profile_summaries()],
            "shown_profile_key": None if shown is None else shown.key,
            "compared_profile_key": None if compared is None else compared.key,
            "classes": self._class_views.classes(workspace.workbench, drawn_sizes),
            "class_set": self._class_views.class_set_state(workspace.workbench, workspace.saved_class_sets),
            "thresholds": self._class_views.thresholds(workspace.review.class_thresholds),
            "suppression": self._class_views.suppression(workspace.review.duplicate_suppression),
            "standard_minimum": ClassThresholdStore.default_minimum_of(workspace.task),
            "standard_overlap_threshold": DuplicateSuppression.DEFAULT_OVERLAP_THRESHOLD,
            "label_mode": self._label_mode(workspace),
            "status": self._status_message(workspace.notifier.status),
            "warning": None if warning is None else self._status_message(warning),
            "activity": workspace.notifier.activity_message,
            "export_progress": self._export_activity(workspace.exports.activity),
            "progress": self._progress(workspace.progress),
            "background_progress": self._progress(workspace.jobs.background_progress),
            "is_busy": workspace.is_busy,
            "class_history": {
                "undo": workspace.workbench.undo_description,
                "redo": workspace.workbench.redo_description,
            },
            "media_history": {
                "undo": workspace.media_list.undo_description,
                "redo": workspace.media_list.redo_description,
            },
            "acceptance_history": {
                "undo": workspace.profiles.acceptance_undo_description,
                "redo": workspace.profiles.acceptance_redo_description,
            },
            "inference": {
                "mode": workspace.inference_mode.value,
                "is_auto": workspace.is_auto_inference,
                "modes": [{"value": mode.value, "label": mode.label} for mode in InferenceMode],
                "pause_reason": workspace.jobs.background_pause_reason if workspace.is_auto_inference else None,
                "is_following_playback": workspace.jobs.is_following_playback,
                "access_repository": workspace.jobs.access_repository,
            },
            "sampling": {"frame_step": workspace.sampling.frame_step},
            "last_export": self._export_report(workspace.exports),
            "upload_directory": str(workspace.upload_directory),
            "accepted_suffixes": list(MediaKind.accepted_suffixes()),
            "image_suffixes": [*sorted(MediaKind.IMAGE.suffixes)],
        }

    @staticmethod
    def _key(frame_key: FrameKey) -> JsonObject:
        return {"path": str(frame_key.path), "frame": frame_key.frame_index}

    @staticmethod
    def _media_entry(
        item: MediaItem, status: MediaStatus, version: str | None, results_revision: str | None
    ) -> JsonObject:
        return {
            "path": str(item.path),
            "name": item.path.name,
            "kind": item.kind.value,
            "state": status.state.value,
            "expected_count": status.expected_count,
            "recognized_count": status.recognized_count,
            "is_file_changed": status.is_file_changed,
            "kept_count": status.kept_count,
            "description": status.description,
            "frame_count": None if item.video is None else item.video.frame_count,
            "fps": None if item.video is None else item.video.fps,
            "is_frame_rate_constant": item.video is None or item.video.frame_seconds is None,
            "version": version,
            "results_revision": results_revision,
        }

    async def _count_kept_findings(self, workspace: Workspace) -> None:
        # The review may change while its findings are counted; one count at a time serves every waiting browser.
        async with self._counting_lock:
            while (count := workspace.read_model.kept_count_preparation()) is not None:
                await asyncio.to_thread(count)

    async def _drawn_sizes(self, workspace: Workspace) -> dict[Path, ImageSize]:
        prompts: PicturePrompts = workspace.workbench.picture_board.prompts
        drawn_paths: set[Path] = {box.frame_key.path for box in prompts.exemplars}
        drawn_paths.update(mark.frame_key.path for mark in prompts.marks)
        drawn: list[MediaItem] = [item for item in workspace.media if item.path in drawn_paths]
        if not drawn:
            return {}
        return await asyncio.to_thread(self._sizes_of, drawn)

    def _sizes_of(self, items: list[MediaItem]) -> dict[Path, ImageSize]:
        sizes: dict[Path, ImageSize] = {}
        for item in items:
            size: ImageSize | None = self._inspected(item).size
            if size is not None:
                sizes[item.path] = size
        return sizes

    async def _inspected_shown_file(self, workspace: Workspace) -> ShownFile | None:
        # Another picture may be shown while the file is inspected; the state then needs that one.
        while (item := workspace.current_item) is not None:
            shown_file: ShownFile = await asyncio.to_thread(self._inspected, item)
            if workspace.current_item is item:
                return shown_file
        return None

    def _inspected(self, item: MediaItem) -> ShownFile:
        try:
            if item.video is not None:
                return ShownFile(item, self._preview_cache.version_of(item.path), item.video.size)
            info: PictureInfo = self._preview_cache.info_of(item.path)
        except Exception as error:
            # One file that cannot be inspected must not keep the page from showing, and closing, the others.
            LOGGER.warning("Could not inspect %s", item.path, exc_info=True)
            return ShownFile(item, None, None if item.video is None else item.video.size, str(error))
        return ShownFile(
            item,
            info.version,
            ImageSize(info.width, info.height),
            is_brightness_adjusted=info.is_brightness_adjusted,
        )

    @staticmethod
    def _current(workspace: Workspace, shown_file: ShownFile) -> JsonValue:
        item: MediaItem = shown_file.item
        frame_key: FrameKey | None = workspace.current_key
        if frame_key is None:
            return None
        return {
            "path": str(item.path),
            "name": item.path.name,
            "kind": item.kind.value,
            "frame": frame_key.frame_index,
            "version": shown_file.version,
            "width": None if shown_file.size is None else shown_file.size.width,
            "height": None if shown_file.size is None else shown_file.size.height,
            "error": shown_file.error,
            "is_brightness_adjusted": shown_file.is_brightness_adjusted,
            "frame_count": None if item.video is None else item.video.frame_count,
            "fps": None if item.video is None else item.video.fps,
            "is_frame_rate_constant": item.video is None or item.video.frame_seconds is None,
            "playback": workspace.playback.state_of(item.path).value,
            "playback_failure": workspace.playback.failure_of(item.path),
            "timestamp": None
            if item.video is None or frame_key.frame_index is None
            else item.video.timestamp_of(frame_key.frame_index),
            "is_sampled": frame_key.frame_index is None or workspace.sampling.is_sampled(frame_key.frame_index),
        }

    @staticmethod
    def _label_mode(workspace: Workspace) -> JsonValue:
        model: RecognitionModel = workspace.models.current_model()
        if model.task is not RecognitionTask.CLASSIFICATION:
            return None
        chosen: LabelMode | None = workspace.review.label_mode
        shown: LabelMode = ClassificationModel.native_label_mode_of(model.backend) if chosen is None else chosen
        return {
            "value": shown.value,
            "modes": [{"value": mode.value, "title": mode.title} for mode in LabelMode],
        }

    @staticmethod
    def _task(workspace: Workspace) -> JsonObject:
        return {
            "value": workspace.task.value,
            "options": [{"value": task.value, "title": task.title} for task in workspace.models.model_selector.tasks],
        }

    @staticmethod
    def _picture_prompt(workspace: Workspace) -> JsonValue:
        frame_key: FrameKey | None = workspace.current_key
        if frame_key is None:
            return None
        prompts: PicturePrompts = workspace.picture_prompts.prompts
        drawn: FramePrompt = prompts.get_frame_prompt(frame_key)
        media_marks: tuple[ObjectMark, ...] = prompts.get_media_prompt(frame_key.path).marks
        objects: dict[int, MarkedObject] = {}
        for mark in media_marks:
            marked: MarkedObject = objects.setdefault(mark.object_id, MarkedObject(mark.class_name))
            marked.frame_indices.append(mark.frame_key.frame_index)
        return {
            "path": str(frame_key.path),
            "frame": frame_key.frame_index,
            "exemplars": [
                {
                    "exemplar_id": box.exemplar_id,
                    "index": index,
                    "class_name": box.class_name,
                    "box": list[JsonValue](box.xyxy),
                    "is_positive": box.is_positive,
                }
                for index, box in enumerate(drawn.exemplars)
            ],
            "marks": [
                {
                    "object_id": mark.object_id,
                    "class_name": mark.class_name,
                    "positive_points": [list[JsonValue](point) for point in mark.positive_points],
                    "negative_points": [list[JsonValue](point) for point in mark.negative_points],
                    "box": None if mark.box is None else list[JsonValue](mark.box),
                }
                for mark in drawn.marks
            ],
            "objects": [
                {
                    "object_id": object_id,
                    "class_name": marked.class_name,
                    "frames": list[JsonValue](marked.frame_indices),
                }
                for object_id, marked in sorted(objects.items())
            ],
            "next_object_id": workspace.picture_prompts.next_object_id(frame_key.path),
            "can_undo": workspace.picture_prompts.can_undo(frame_key.path),
            "can_redo": workspace.picture_prompts.can_redo(frame_key.path),
        }

    @staticmethod
    def _progress(progress: RunProgress | None) -> JsonValue:
        if progress is None:
            return None
        return {
            "title": progress.title,
            "processed_count": progress.processed_count,
            "total_count": progress.total_count,
        }

    @staticmethod
    def _export_activity(activity: ExportActivity | None) -> JsonValue:
        if activity is None:
            return None
        return {
            "media": activity.media_kind.value,
            "title": activity.step.title,
            "processed_count": activity.step.processed_count,
            "total_count": activity.step.total_count,
            "is_cancelling": activity.is_cancelling,
        }

    @staticmethod
    def _status_message(message: StatusMessage) -> JsonObject:
        return {"message": message.text, "serial": message.serial, "is_warning": message.is_warning}

    @staticmethod
    def _export_report(exports: ExportCoordinator) -> JsonValue:
        report: ExportReport | None = exports.last_export
        media_kind: MediaKind | None = exports.last_export_media_kind
        if report is None or media_kind is None:
            return None
        return {
            "media": media_kind.value,
            "format_name": report.format_name,
            "output_directory": str(report.output_directory),
            "picture_count": report.picture_count,
            "finding_count": report.finding_count,
            "file_count": report.file_count,
        }
