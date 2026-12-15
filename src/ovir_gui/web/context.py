import asyncio
from collections.abc import Iterable
from pathlib import Path

from ..inference import BenchmarkCatalog, ModelHubAccount
from ..workspace import Workspace
from .embedding.object_document_builder import ObjectDocumentBuilder
from .payloads.class_view_builder import ClassViewBuilder
from .payloads.model_panel_builder import ModelPanelBuilder
from .payloads.page_state_builder import PageStateBuilder
from .payloads.reply_builder import ReplyBuilder
from .payloads.result_view_builder import ResultViewBuilder
from .payloads.statistics_view_builder import StatisticsViewBuilder
from .previews.cache import PicturePreviewCache
from .reference_drafts.store import ReferenceDraftStore
from .server_files.directory_browser import DirectoryBrowser
from .server_files.server_path import ServerPath
from .workspace_adapters.event_hub import EventHub


class WebContext:
    """What the request handlers share: the workspace, created once the event loop runs, and the helpers around it."""

    def __init__(self, working_directory: Path) -> None:
        """
        Create the helpers; ``attach`` adds the workspace.

        Parameters
        ----------
        working_directory : Path
            Directory the server was started in, listed first when browsing the server.
        """
        self._workspace: Workspace | None = None
        self.working_directory: Path = working_directory
        self.hub: EventHub = EventHub()
        self.preview_cache: PicturePreviewCache = PicturePreviewCache()
        self.result_views: ResultViewBuilder = ResultViewBuilder()
        self.class_views: ClassViewBuilder = ClassViewBuilder()
        self.statistics_views: StatisticsViewBuilder = StatisticsViewBuilder()
        self.replies: ReplyBuilder = ReplyBuilder()
        self.page_state: PageStateBuilder = PageStateBuilder(
            self.preview_cache, ModelPanelBuilder(BenchmarkCatalog.bundled()), self.class_views, self.result_views
        )
        self.drafts: ReferenceDraftStore = ReferenceDraftStore()
        self.documents: ObjectDocumentBuilder = ObjectDocumentBuilder()
        self.browser: DirectoryBrowser = DirectoryBrowser(working_directory, {})
        self.model_hub_account: ModelHubAccount = ModelHubAccount()

    @property
    def workspace(self) -> Workspace:
        """
        Workspace of the running server.

        Returns
        -------
        Workspace
            Workspace attached at start.

        Raises
        ------
        RuntimeError
            If the server has not started yet.
        """
        if self._workspace is None:
            raise RuntimeError("The workspace is not ready yet.")
        return self._workspace

    def attach(self, workspace: Workspace) -> None:
        """
        Use the workspace created at start.

        Parameters
        ----------
        workspace : Workspace
            Workspace running on the event loop of the server.
        """
        self._workspace = workspace
        workspace.notifier.add_observer(self.hub)
        self.browser = DirectoryBrowser(
            self.working_directory,
            {
                "Working directory": self.working_directory,
                "Home": Path.home(),
                "Uploads": workspace.stores.upload_store.directory,
            },
        )

    def open_paths_of(self, texts: Iterable[str]) -> list[Path]:
        """
        Name paths of a request as open files are named.

        A file can thereby be named by the path it was opened with, e.g. through a symbolic link.

        Parameters
        ----------
        texts : Iterable[str]
            Paths sent by the browser.

        Returns
        -------
        list[Path]
            Resolved paths in the order given, whether or not they are open.

        Raises
        ------
        ValueError
            If a path starts with the home directory of an unknown user.
        """
        open_paths: frozenset[Path] = frozenset(item.path for item in self.workspace.media)
        paths: list[Path] = [Path(text) for text in texts]
        return [path if path in open_paths else ServerPath.resolved(str(path)) for path in paths]

    async def media_opened(self) -> None:
        """Wait until every file being opened has been added to the workspace."""
        opened: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.workspace.media_list.when_opened(lambda: None if opened.done() else opened.set_result(None))
        await opened

    def detach(self) -> None:
        """Stop using the workspace, e.g. when the server stops."""
        if self._workspace is not None:
            self._workspace.notifier.remove_observer(self.hub)
        self._workspace = None
