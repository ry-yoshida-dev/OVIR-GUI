import asyncio
from pathlib import Path
from typing import ClassVar

from dataclass_initializer import DataclassInitializer
from fastapi import APIRouter, Response
from open_vocabulary_classification import AggregationStep, PromptAggregation

from ...data_types import JsonObject
from ...export import ListedFindingsWriter
from ...inference import (
    ComputeDevice,
    ComputePrecision,
    LicensedDependency,
    ModelProfile,
    ModelSelection,
    StoredWeights,
)
from ...media import FrameKey
from ...result_library import ResultCatalog
from ...results import RecognitionTask
from ...review import ClassThresholds, DuplicateSuppression
from ...workspace import Workspace
from ..context import WebContext
from ..json_response import JsonResponse
from ..request_bodies.picture_findings import PictureFindings
from ..request_bodies.recognition.approval import ApprovalBody
from ..request_bodies.recognition.model_settings.label_mode import LabelModeBody
from ..request_bodies.recognition.model_settings.license import LicenseBody
from ..request_bodies.recognition.model_settings.model_unloading import ModelUnloadingBody
from ..request_bodies.recognition.model_settings.preset import PresetBody
from ..request_bodies.recognition.model_settings.selection import ModelSelectionBody
from ..request_bodies.recognition.model_settings.task import TaskBody
from ..request_bodies.recognition.model_settings.text_templates import TextTemplatesBody
from ..request_bodies.recognition.model_settings.usage import UsageBody
from ..request_bodies.recognition.model_settings.weights import WeightsBody
from ..request_bodies.recognition.profile import ProfileBody
from ..request_bodies.recognition.profiles import ProfilesBody
from ..request_bodies.recognition.review.acceptance import AcceptanceBody
from ..request_bodies.recognition.review.suppression import SuppressionBody
from ..request_bodies.recognition.review.table import TableBody
from ..request_bodies.recognition.review.thresholds import ThresholdsBody
from ..request_bodies.recognition.run_all import RunAllBody
from ..request_bodies.recognition.warning import WarningBody


class RecognitionRoutes:
    """
    Requests about the state, models and results.

    They read the state, choose the task and model, accept the licenses of optional modules, list and delete downloaded
    weights, run recognitions, and review and compare the stored results.
    """

    CSV_FILE_NAME: ClassVar[str] = "findings.csv"

    def __init__(self, context: WebContext) -> None:
        """
        Handle requests on the shared workspace.

        Parameters
        ----------
        context : WebContext
            Shared workspace and helpers.
        """
        self._context: WebContext = context

    def router(self) -> APIRouter:
        """
        Routes of the recognition requests.

        Returns
        -------
        APIRouter
            Router under ``/api``.
        """
        router: APIRouter = APIRouter(prefix="/api")
        context: WebContext = self._context

        @router.get("/state")
        async def state(media_since: str | None = None) -> JsonResponse:
            return JsonResponse(await context.page_state.state(context.workspace, media_since))

        @router.post("/warning/dismiss")
        async def dismiss_warning(body: WarningBody) -> JsonObject:
            context.workspace.notifier.dismiss_warning(body.serial)
            return {}

        @router.get("/results")
        async def results(since: str | None = None) -> JsonResponse:
            return JsonResponse(await context.result_views.results(context.workspace, since))

        @router.get("/frame")
        async def frame(path: str, frame: int | None = None) -> JsonResponse:
            return JsonResponse(await context.result_views.frame(context.workspace, Path(path), frame))

        @router.get("/video-frames")
        async def video_frames(
            path: str, after: int | None = None, until: int | None = None, since: str | None = None
        ) -> JsonResponse:
            return JsonResponse(
                await context.result_views.video_frames(context.workspace, Path(path), after, until, since)
            )

        @router.get("/timeline")
        async def timeline(path: str) -> JsonResponse:
            return JsonResponse(await context.timelines.timeline(context.workspace, Path(path)))

        @router.get("/statistics")
        async def statistics() -> JsonResponse:
            return JsonResponse(await context.statistics_views.statistics(context.workspace))

        @router.put("/task")
        async def select_task(body: TaskBody) -> JsonObject:
            await context.media_opened()
            context.workspace.select_task(RecognitionTask(body.task))
            await context.media_opened()
            return {}

        @router.put("/model")
        async def select_model(body: ModelSelectionBody) -> JsonObject:
            workspace: Workspace = context.workspace
            workspace.models.select_settings(
                ModelSelection(
                    task=workspace.task,
                    backend=body.backend,
                    preset_name=body.preset_name,
                    device=ComputeDevice(body.device),
                    precision=ComputePrecision(body.precision),
                    confidence_threshold=body.confidence_threshold,
                    nms_iou_threshold=body.nms_iou_threshold,
                    image_pooling=body.image_pooling,
                    box_detector_label=body.box_detector_label,
                    tiling_grid_sizes=tuple(body.tiling_grid_sizes),
                    text_templates=None if body.text_templates is None else tuple(body.text_templates),
                    aggregation=None
                    if body.aggregation is None
                    else PromptAggregation(
                        tuple(
                            DataclassInitializer.build(AggregationStep, step.model_dump()) for step in body.aggregation
                        )
                    ),
                    batch_size=body.batch_size,
                    picture_long_side_limit=body.picture_long_side_limit,
                )
            )
            return {}

        @router.put("/model/preset")
        async def select_preset(body: PresetBody) -> JsonObject:
            context.workspace.models.select_preset(body.family, body.preset_name)
            return {}

        @router.put("/model/usage")
        async def select_usage(body: UsageBody) -> JsonObject:
            context.workspace.models.select_usage(body.target, body.is_tracking)
            return {}

        @router.get("/model/weights")
        async def stored_weights() -> JsonObject:
            workspace: Workspace = context.workspace
            weights: tuple[StoredWeights, ...] = await asyncio.to_thread(workspace.models.stored_weights)
            return {
                "stored": [
                    {
                        "weights_path": stored.weights_path,
                        "size_bytes": stored.size_bytes,
                        "is_in_use": workspace.models.is_weights_in_use(stored.weights_path),
                    }
                    for stored in weights
                ]
            }

        @router.post("/model/weights/delete")
        async def delete_weights(body: WeightsBody) -> JsonObject:
            await asyncio.to_thread(context.workspace.models.weights_deletion(body.weights_path))
            return {}

        @router.post("/licenses/accept")
        async def accept_license(body: LicenseBody) -> JsonObject:
            context.workspace.models.accept_license(LicensedDependency(body.dependency))
            return {}

        @router.post("/run")
        async def run(body: ApprovalBody) -> JsonObject:
            return context.replies.reply(context.workspace.jobs.run_current(body.is_skipping_approved))

        @router.post("/run-all")
        async def run_all(body: RunAllBody) -> JsonObject:
            return context.replies.reply(context.workspace.jobs.run_all(body.is_skipping_approved, body.start_frame))

        @router.post("/update-outdated")
        async def update_outdated(body: ApprovalBody) -> JsonObject:
            return context.replies.reply(context.workspace.jobs.update_outdated(body.is_skipping_approved))

        @router.post("/cancel")
        async def cancel() -> JsonObject:
            context.workspace.jobs.cancel()
            return {}

        @router.post("/profiles/select")
        async def select_profile(body: ProfileBody) -> JsonObject:
            workspace: Workspace = context.workspace
            workspace.profiles.select(self._profile_of(workspace, body))
            return {}

        @router.post("/profiles/remove")
        async def remove_profiles(body: ProfilesBody) -> JsonObject:
            workspace: Workspace = context.workspace
            workspace.profiles.remove(tuple(workspace.read_model.profile_of_key(key) for key in body.keys))
            return {}

        @router.put("/comparison")
        async def compare(body: ProfileBody) -> JsonObject:
            workspace: Workspace = context.workspace
            workspace.profiles.compare_with(None if body.key is None else self._profile_of(workspace, body))
            return {}

        @router.post("/findings/acceptance")
        async def set_acceptance(body: AcceptanceBody) -> JsonObject:
            context.workspace.profiles.set_accepted(PictureFindings.grouped(body.findings), body.is_accepted)
            return {}

        @router.post("/findings/acceptance/undo")
        async def undo_acceptance() -> JsonObject:
            context.workspace.profiles.undo_acceptance()
            return {}

        @router.post("/findings/acceptance/redo")
        async def redo_acceptance() -> JsonObject:
            context.workspace.profiles.redo_acceptance()
            return {}

        @router.put("/thresholds")
        async def set_thresholds(body: ThresholdsBody) -> JsonObject:
            context.workspace.review.set_class_thresholds(
                ClassThresholds(body.default_minimum, body.class_minimums, body.prompt_minimums)
            )
            return {}

        @router.put("/suppression")
        async def set_suppression(body: SuppressionBody) -> JsonObject:
            context.workspace.review.set_duplicate_suppression(
                DuplicateSuppression(body.is_enabled, body.overlap_threshold, body.class_overlap_thresholds)
            )
            return {}

        @router.put("/text-templates")
        async def set_text_templates(body: TextTemplatesBody) -> JsonObject:
            context.workspace.text_templates.replace(tuple(body.templates))
            return {}

        @router.put("/model-unloading")
        async def set_model_unloading(body: ModelUnloadingBody) -> JsonObject:
            context.workspace.jobs.set_idle_unload_minutes(body.idle_minutes)
            return {}

        @router.put("/label-mode")
        async def set_label_mode(body: LabelModeBody) -> JsonObject:
            context.workspace.review.set_label_mode(body.label_mode)
            return {}

        @router.post("/findings/csv")
        async def table_csv(body: TableBody) -> Response:
            workspace: Workspace = context.workspace
            catalog: ResultCatalog | None = workspace.read_model.shown_catalog()
            if catalog is None:
                raise KeyError("No results are shown.")
            writer: ListedFindingsWriter = ListedFindingsWriter(catalog, {item.path: item for item in workspace.media})
            rows: list[tuple[FrameKey, int]] = [
                (FrameKey(Path(reference.path), reference.frame), reference.index) for reference in body.findings
            ]
            content: bytes = await asyncio.to_thread(writer.write, rows)
            return Response(
                content=content,
                media_type="text/csv",
                headers={"Content-Disposition": f'attachment; filename="{self.CSV_FILE_NAME}"'},
            )

        return router

    @staticmethod
    def _profile_of(workspace: Workspace, body: ProfileBody) -> ModelProfile:
        if body.key is None:
            raise KeyError("No model given.")
        return workspace.read_model.profile_of_key(body.key)
