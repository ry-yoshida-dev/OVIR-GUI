from pathlib import Path

from fastapi import APIRouter

from ...data_types import JsonObject
from ...media import FrameKey
from ...prompting import ExemplarBox, ObjectMark
from ...workspace import Workspace
from ..context import WebContext
from ..request_bodies.box_corners import BoxCorners
from ..request_bodies.path import PathBody
from ..request_bodies.picture_prompts.drawings_removal import DrawingsRemovalBody
from ..request_bodies.picture_prompts.exemplar import ExemplarBody
from ..request_bodies.picture_prompts.exemplar_removal import ExemplarRemovalBody
from ..request_bodies.picture_prompts.mark import MarkBody
from ..request_bodies.picture_prompts.mark_removal import MarkRemovalBody
from ..request_bodies.picture_prompts.picture import PictureBody


class PicturePromptRoutes:
    """
    Requests drawing exemplar boxes and object marks on the open pictures.

    Those edits are undone and redone per media file.
    """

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
        Routes of the drawing requests.

        Returns
        -------
        APIRouter
            Router under ``/api``.
        """
        router: APIRouter = APIRouter(prefix="/api")
        context: WebContext = self._context

        @router.post("/prompts/exemplars")
        async def add_exemplar(body: ExemplarBody) -> JsonObject:
            workspace: Workspace = context.workspace
            frame_key: FrameKey = self._frame_key_of(workspace, body.path, body.frame)
            self._require_class(workspace, body.class_name)
            corners: BoxCorners = BoxCorners.of(body.box)
            box: ExemplarBox = ExemplarBox(
                frame_key=frame_key,
                class_name=body.class_name,
                left=corners.left,
                top=corners.top,
                right=corners.right,
                bottom=corners.bottom,
                is_positive=body.is_positive,
            )
            workspace.picture_prompts.edit(frame_key, lambda board: board.add_exemplar(box))
            return {}

        @router.post("/prompts/exemplars/remove")
        async def remove_exemplar(body: ExemplarRemovalBody) -> JsonObject:
            workspace: Workspace = context.workspace
            frame_key: FrameKey = self._frame_key_of(workspace, body.path, body.frame)
            workspace.picture_prompts.edit(frame_key, lambda board: board.remove_exemplar(frame_key, body.index))
            return {}

        @router.put("/prompts/marks")
        async def set_mark(body: MarkBody) -> JsonObject:
            workspace: Workspace = context.workspace
            frame_key: FrameKey = self._frame_key_of(workspace, body.path, body.frame)
            self._require_class(workspace, body.class_name)
            object_id: int = (
                workspace.workbench.picture_board.next_object_id(frame_key.path)
                if body.object_id is None
                else body.object_id
            )
            mark: ObjectMark = ObjectMark(
                frame_key=frame_key,
                object_id=object_id,
                class_name=body.class_name,
                positive_points=self._points_of(body.positive_points),
                negative_points=self._points_of(body.negative_points),
                box=None if body.box is None else BoxCorners.of(body.box).xyxy,
            )
            workspace.picture_prompts.edit(frame_key, lambda board: board.set_mark(mark))
            return {"object_id": object_id}

        @router.post("/prompts/marks/remove")
        async def remove_mark(body: MarkRemovalBody) -> JsonObject:
            workspace: Workspace = context.workspace
            path: Path = Path(body.path)
            if body.frame is None and workspace.media_item(path).is_video:
                workspace.picture_prompts.edit(
                    workspace.media_item(path).key_at(None), lambda board: board.remove_object(path, body.object_id)
                )
                return {}
            frame_key: FrameKey = self._frame_key_of(workspace, body.path, body.frame)
            workspace.picture_prompts.edit(frame_key, lambda board: board.remove_mark(frame_key, body.object_id))
            return {}

        @router.post("/prompts/remove")
        async def remove_drawings(body: DrawingsRemovalBody) -> JsonObject:
            workspace: Workspace = context.workspace
            frame_key: FrameKey = self._frame_key_of(workspace, body.path, body.frame)
            workspace.picture_prompts.edit(
                frame_key, lambda board: board.remove_drawings(frame_key, body.exemplar_indices, body.object_ids)
            )
            return {}

        @router.post("/prompts/clear")
        async def clear_picture(body: PictureBody) -> JsonObject:
            workspace: Workspace = context.workspace
            frame_key: FrameKey = self._frame_key_of(workspace, body.path, body.frame)
            workspace.picture_prompts.edit(frame_key, lambda board: board.clear_picture(frame_key))
            return {}

        @router.post("/prompts/undo")
        async def undo(body: PathBody) -> JsonObject:
            context.workspace.picture_prompts.undo(Path(body.path))
            return {}

        @router.post("/prompts/redo")
        async def redo(body: PathBody) -> JsonObject:
            context.workspace.picture_prompts.redo(Path(body.path))
            return {}

        return router

    @staticmethod
    def _frame_key_of(workspace: Workspace, path: str, frame: int | None) -> FrameKey:
        return workspace.media_item(Path(path)).key_at(frame)

    @staticmethod
    def _require_class(workspace: Workspace, class_name: str) -> None:
        if class_name not in workspace.workbench.class_names:
            raise KeyError(f"'{class_name}' is not a class. Add it to the classes first.")

    @staticmethod
    def _points_of(values: list[list[float]]) -> tuple[tuple[float, float], ...]:
        points: list[tuple[float, float]] = []
        for value in values:
            if len(value) != 2:
                raise ValueError(f"a point needs x and y. got {value}")
            points.append((value[0], value[1]))
        return tuple(points)
