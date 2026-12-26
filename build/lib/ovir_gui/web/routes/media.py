import asyncio
import mimetypes
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, ClassVar

from fastapi import APIRouter, File, Header, Query, Response, UploadFile
from fastapi.responses import FileResponse

from ...data_types import JsonObject, JsonValue
from ...media import InferenceMode, MediaItem, VideoInfo
from ...workspace import ClosedUploads, MissingFileResults, MissingFileSelection, UploadSelection, Workspace
from ..context import WebContext
from ..previews.cache import PicturePreviewCache
from ..previews.image import ImagePreview
from ..previews.key import PreviewKey
from ..request_bodies.media.inference import InferenceBody
from ..request_bodies.media.missing_files import MissingFilesBody
from ..request_bodies.media.paths import PathsBody
from ..request_bodies.media.sampling import SamplingBody
from ..request_bodies.media.show import ShowBody
from ..request_bodies.path import PathBody

type MaxSide = Annotated[
    int | None, Query(ge=PicturePreviewCache.THUMBNAIL_MIN_SIDE, le=PicturePreviewCache.IMAGE_MAX_SIDE)
]


class MediaRoutes:
    """
    Requests about images and videos.

    They open, close, show and upload media, delete the uploads no task has open and the results of missing files, serve
    previews, frame times, the video files played in the browser and their playable copies, and set video sampling,
    background recognition and server folder listings.
    """

    VIDEO_CACHE_CONTROL: ClassVar[str] = "private, no-cache"
    VERSIONED_CACHE_CONTROL: ClassVar[str] = "private, max-age=86400"
    SHOWN_FOLDER_COUNT: ClassVar[int] = 3
    FALLBACK_VIDEO_MEDIA_TYPE: ClassVar[str] = "application/octet-stream"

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
        Routes of the media requests.

        Returns
        -------
        APIRouter
            Router under ``/api``.
        """
        router: APIRouter = APIRouter(prefix="/api")
        context: WebContext = self._context

        @router.post("/media/open")
        async def open_media(body: PathsBody) -> JsonObject:
            workspace: Workspace = context.workspace
            paths: list[Path] = [context.folders.resolved(path) for path in body.paths]
            workspace.media_list.open_paths(paths, is_permitted=context.folders.contains)
            await context.media_opened()
            open_paths: frozenset[Path] = frozenset(item.path for item in workspace.media)
            unopened_paths: list[JsonValue] = await asyncio.to_thread(self._unopened, body.paths, paths, open_paths)
            return {"unopened_paths": unopened_paths}

        @router.post("/media/close")
        async def close_media(body: PathsBody) -> JsonObject:
            context.workspace.media_list.close(context.open_paths_of(body.paths))
            return {}

        @router.post("/media/undo")
        async def undo_media() -> JsonObject:
            context.workspace.media_list.undo()
            return {}

        @router.post("/media/redo")
        async def redo_media() -> JsonObject:
            context.workspace.media_list.redo()
            return {}

        @router.post("/media/show")
        async def show(body: ShowBody) -> JsonObject:
            [path] = context.open_paths_of([body.path])
            context.workspace.show(path, body.frame, body.is_playing)
            return {"is_following_playback": context.workspace.jobs.is_following_playback}

        @router.put("/sampling")
        async def set_sampling(body: SamplingBody) -> JsonObject:
            context.workspace.set_sampling(body.frame_step)
            return {}

        @router.put("/inference")
        async def set_inference(body: InferenceBody) -> JsonObject:
            context.workspace.set_inference(InferenceMode(body.mode), body.is_auto)
            return {}

        @router.post("/inference/retry")
        async def retry_inference() -> JsonObject:
            context.workspace.jobs.retry_background()
            return {}

        @router.post("/uploads")
        async def upload(
            files: Annotated[list[UploadFile], File()], is_first_shown: Annotated[bool, Query()] = True
        ) -> JsonObject:
            workspace: Workspace = context.workspace
            context.receiving_upload_count += 1
            try:
                async with context.upload_lock:
                    saved_paths: list[Path] = [
                        await asyncio.to_thread(workspace.save_upload, upload_file.filename or "", upload_file.file)
                        for upload_file in files
                    ]
                    workspace.media_list.open_paths(saved_paths, is_first_shown)
                    await context.media_opened()
            finally:
                context.receiving_upload_count -= 1
            return {}

        @router.get("/uploads/closed")
        async def closed_uploads() -> JsonObject:
            selection: UploadSelection = await self._closed_upload_selection()
            return {
                "file_count": len(selection.paths),
                "size_bytes": selection.byte_count,
                "is_closing_undoable": selection.is_closing_undoable,
            }

        @router.post("/uploads/closed/delete")
        async def delete_closed_uploads() -> JsonObject:
            if context.receiving_upload_count:
                raise ValueError("Files are being uploaded; delete the closed uploads once they are added.")
            async with context.upload_lock:
                selection: UploadSelection = await self._closed_upload_selection()
                uploads: ClosedUploads = context.workspace.closed_uploads
                deleted: UploadSelection = uploads.forget(selection)
                await asyncio.to_thread(uploads.delete, deleted)
            uploads.report(deleted)
            return {}

        @router.get("/results/missing")
        async def missing_file_results() -> JsonObject:
            await context.media_opened()
            missing: MissingFileResults = context.workspace.missing_file_results
            found: MissingFileSelection = await asyncio.to_thread(missing.find, missing.open_paths())
            return {
                "serial": found.serial,
                "file_count": len(found.paths),
                "size_bytes": found.byte_count,
                "folders": [str(folder) for folder in found.folders[: self.SHOWN_FOLDER_COUNT]],
                "folder_count": len(found.folders),
            }

        @router.post("/results/missing/delete")
        async def delete_missing_file_results(body: MissingFilesBody) -> JsonObject:
            missing: MissingFileResults = context.workspace.missing_file_results
            paths: tuple[Path, ...] = await asyncio.to_thread(missing.still_missing, missing.found(body.serial))
            await context.media_opened()
            missing.forget(paths)
            return {}

        @router.get("/media/image")
        async def image(
            path: str,
            v: str | None = None,
            max_side: MaxSide = None,
            if_none_match: Annotated[str | None, Header()] = None,
        ) -> Response:
            return await self._picture_response(path, None, v, max_side, if_none_match)

        @router.get("/media/frame")
        async def frame(
            path: str,
            frame: int,
            v: str | None = None,
            max_side: MaxSide = None,
            if_none_match: Annotated[str | None, Header()] = None,
        ) -> Response:
            return await self._picture_response(path, frame, v, max_side, if_none_match)

        @router.get("/media/frame-times")
        async def frame_times(path: str, response: Response, v: str | None = None) -> JsonObject:
            video: VideoInfo = context.workspace.media_item(Path(path)).video_info
            if v:
                response.headers["Cache-Control"] = self.VERSIONED_CACHE_CONTROL
            return {"seconds": [round(video.seconds_of(index), 6) for index in range(video.frame_count)]}

        @router.post("/media/playback")
        async def prepare_playback(body: PathBody) -> JsonObject:
            context.workspace.playback.prepare(Path(body.path))
            return {}

        @router.get("/media/video")
        async def video(path: str) -> FileResponse:
            played: Path = context.workspace.playback.path_of(Path(path))
            media_type: str | None = mimetypes.guess_type(played.name)[0]
            return FileResponse(
                played,
                media_type=media_type or self.FALLBACK_VIDEO_MEDIA_TYPE,
                headers={"Cache-Control": self.VIDEO_CACHE_CONTROL},
            )

        @router.get("/files")
        async def files(path: Annotated[str | None, Query()] = None) -> JsonObject:
            directory: Path | None = None if path is None else context.folders.resolved(path)
            return await asyncio.to_thread(context.browser.listing_of, directory)

        return router

    @staticmethod
    def _unopened(texts: Sequence[str], paths: Sequence[Path], open_paths: frozenset[Path]) -> list[JsonValue]:
        """Given files that are not open, such as missing or unsupported ones; folders are not listed."""

        def is_listed(path: Path) -> bool:
            try:
                return not path.is_dir() and path.resolve() not in open_paths
            except OSError:
                # In a folder this user may not look into, so it was not opened either.
                return True

        return [text for text, path in zip(texts, paths, strict=True) if is_listed(path)]

    async def _closed_upload_selection(self) -> UploadSelection:
        """Find the uploaded files no task has open, once every file being opened has been added."""
        await self._context.media_opened()
        uploads: ClosedUploads = self._context.workspace.closed_uploads
        kept_paths, restorable_paths = uploads.open_paths()
        return await asyncio.to_thread(uploads.find, kept_paths, restorable_paths)

    async def _picture_response(
        self, path: str, frame: int | None, version: str | None, max_side: int | None, if_none_match: str | None
    ) -> Response:
        """
        Answer with an encoded picture.

        The browser keeps it when its address names the file version, else asks again before every use and gets it only
        when it changed.
        """
        cache: PicturePreviewCache = self._context.preview_cache
        item: MediaItem = self._context.workspace.media_item(Path(path))
        key: PreviewKey = await asyncio.to_thread(cache.key_of, item, frame, max_side)
        if not version and key.is_held_by(if_none_match):
            return ImagePreview.unchanged_response(key.entity_tag)
        preview: ImagePreview = await asyncio.to_thread(cache.preview, item, key)
        return preview.response(None if version else key.entity_tag)
