import asyncio
import logging
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import ClassVar

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse
from PIL import Image
from web_auth_server import AccessGuard

from ..inference import ModelSelector, RecognizerSession
from ..workspace import Workspace, WorkspaceStores
from .context import WebContext
from .embedding.policy import EmbeddingPolicy
from .interface_files import InterfaceFiles
from .middleware.framing_headers import FramingHeaders
from .routes.classes import ClassRoutes
from .routes.embedding import EmbeddingRoutes
from .routes.export import ExportRoutes
from .routes.media import MediaRoutes
from .routes.model_hub import ModelHubRoutes
from .routes.picture_prompts import PicturePromptRoutes
from .routes.recognition import RecognitionRoutes
from .workspace_adapters.asyncio_task_scheduler import AsyncioTaskScheduler

LOGGER: logging.Logger = logging.getLogger(__name__)


class WebApplication:
    """
    Web server of the application.

    It offers a JSON API over the workspace, a WebSocket telling the browsers what changed, and the single-page user
    interface built into ``static``.

    The workspace is created when the server starts, on its event loop, and shut down with it: inference and the
    encoding of playable copies stop, the current mini-batch, outcomes and exports in flight are awaited for up to
    ``SHUTDOWN_WAIT_SECONDS`` each, and the results and the session are saved. Errors caused by the request, such as
    an invalid class name or an unknown image, are answered with status 400 and their message. Only a browser that
    opened the address with the access token can use the server (see ``AccessGuard``), and only pages of the server
    and of the parent origins of the embedding policy may show it in a frame (see ``FramingHeaders``).
    """

    STATIC_DIRECTORY: ClassVar[Path] = Path(__file__).parent / "static"
    SHUTDOWN_WAIT_SECONDS: ClassVar[float] = 60.0
    CLIENT_ERRORS: ClassVar[tuple[type[Exception], ...]] = (
        ValueError,
        KeyError,
        IndexError,
        OSError,
        ModuleNotFoundError,
        Image.DecompressionBombError,
    )
    FORBIDDEN_MESSAGE: ClassVar[str] = (
        "Open the address printed in the terminal where ovir-gui was started; it carries the access token."
    )
    MISSING_FRONTEND_PAGE: ClassVar[str] = (
        "<!doctype html><title>OVIR</title><h1>OVIR</h1>"
        + "<p>The web interface has not been built. Run <code>npm install && npm run build</code> in "
        + "<code>frontend/</code>; the API is served under <code>/api</code>.</p>"
    )

    def __init__(
        self,
        model_selector: ModelSelector,
        stores: WorkspaceStores,
        initial_paths: Sequence[Path],
        working_directory: Path,
        access_token: str,
        cookie_name: str,
        embedding_policy: EmbeddingPolicy,
        session: RecognizerSession | None = None,
        root_directories: Sequence[Path] = (),
    ) -> None:
        """
        Prepare the application; the workspace is created when the server starts.

        Parameters
        ----------
        model_selector : ModelSelector
            Presets of every task and the devices of this machine.
        stores : WorkspaceStores
            Data directories of the workspace.
        initial_paths : Sequence[Path]
            Images, videos or directories opened at start; without any, the media of the last session are opened again.
        working_directory : Path
            Directory the server was started in.
        access_token : str
            Secret a browser presents once, in the ``token`` query parameter, to use the server.
        cookie_name : str
            Name of the cookie keeping the access token in the browser.
        embedding_policy : EmbeddingPolicy
            Pages of other applications allowed to show the interface in a frame.
        session : RecognizerSession | None, optional
            Session keeping the loaded model; by default a new one checking the Hugging Face account first.
        root_directories : Sequence[Path], optional
            Folders the browser is limited to listing, opening and exporting into; every folder when empty.
        """
        self._model_selector: ModelSelector = model_selector
        self._embedding_policy: EmbeddingPolicy = embedding_policy
        self._stores: WorkspaceStores = stores
        self._initial_paths: tuple[Path, ...] = tuple(initial_paths)
        self._session: RecognizerSession | None = session
        self._access_token: str = access_token
        self._cookie_name: str = cookie_name
        self._context: WebContext = WebContext(working_directory, root_directories)

    @property
    def context(self) -> WebContext:
        """
        Workspace and helpers shared by the request handlers.

        Returns
        -------
        WebContext
            Context of the application.
        """
        return self._context

    def build(self) -> FastAPI:
        """
        Assemble the ASGI application.

        Returns
        -------
        FastAPI
            Application serving the API, the event WebSocket and the user interface.
        """
        application: FastAPI = FastAPI(
            title="OVIR", lifespan=self._lifespan, docs_url=None, redoc_url=None, openapi_url=None
        )
        application.add_middleware(
            AccessGuard,
            token=self._access_token,
            cookie_name=self._cookie_name,
            forbidden_message=self.FORBIDDEN_MESSAGE,
        )
        application.add_middleware(FramingHeaders, policy=self._embedding_policy)
        for error_type in self.CLIENT_ERRORS:
            application.add_exception_handler(error_type, self._client_error)
        for routes in (
            MediaRoutes(self._context),
            RecognitionRoutes(self._context),
            ModelHubRoutes(self._context),
            ClassRoutes(self._context),
            PicturePromptRoutes(self._context),
            ExportRoutes(self._context),
            EmbeddingRoutes(self._context, self._embedding_policy),
        ):
            application.include_router(routes.router())
        context: WebContext = self._context

        @application.websocket("/api/events")
        async def events(socket: WebSocket) -> None:
            await context.hub.serve(socket)

        if (self.STATIC_DIRECTORY / "index.html").is_file():
            application.mount("/", InterfaceFiles(directory=self.STATIC_DIRECTORY, html=True), name="static")
        else:

            @application.get("/")
            async def missing_frontend() -> HTMLResponse:
                return HTMLResponse(self.MISSING_FRONTEND_PAGE)

        return application

    @asynccontextmanager
    async def _lifespan(self, application: FastAPI) -> AsyncGenerator[None]:
        scheduler: AsyncioTaskScheduler = AsyncioTaskScheduler(asyncio.get_running_loop())
        session: RecognizerSession = (
            self._session if self._session is not None else RecognizerSession(self._context.model_hub_account)
        )
        workspace: Workspace = Workspace(self._model_selector, self._stores, scheduler, session)
        self._context.attach(workspace)
        if self._initial_paths:
            workspace.media_list.open_paths(self._initial_paths, is_undoable=False)
        else:
            workspace.media_list.restore_session()
        workspace.watch_files()
        await self._context.media_opened()
        try:
            yield
        finally:
            self._context.detach()
            self._context.model_hub_account.cancel_browser_logins()
            workspace.stop()
            is_worker_quit: bool = await asyncio.to_thread(workspace.wait_until_stopped, self.SHUTDOWN_WAIT_SECONDS)
            if not is_worker_quit:
                LOGGER.warning(
                    "Inference did not stop within %s seconds; quitting without it.", self.SHUTDOWN_WAIT_SECONDS
                )
            await scheduler.settle(self.SHUTDOWN_WAIT_SECONDS)
            workspace.save_now()

    @staticmethod
    async def _client_error(request: Request, error: Exception) -> JSONResponse:
        message: str = str(error.args[0]) if isinstance(error, KeyError) and error.args else str(error)
        if not isinstance(error, ValueError | PermissionError):
            # A missing key, a bad index or a full disk may be a bug rather than a mistake in the request; a refused
            # path, outside the root folders or not readable, is not.
            LOGGER.warning("%s %s answered 400: %r", request.method, request.url.path, error, exc_info=error)
        return JSONResponse(status_code=400, content={"detail": message})
