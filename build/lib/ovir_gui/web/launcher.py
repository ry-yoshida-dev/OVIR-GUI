import contextlib
import ipaddress
import platform
import socket
import sys
import webbrowser
from collections.abc import Generator, Sequence
from pathlib import Path
from threading import Timer
from typing import ClassVar
from urllib.parse import quote

import uvicorn

from ..inference import DeviceAvailability, ModelSelector, PresetCatalog
from ..workspace import WorkspaceStores
from .address_page import AddressPage
from .application import WebApplication
from .embedding.policy import EmbeddingPolicy
from .launch_error import LaunchError
from .middleware.access_guard import AccessGuard
from .server_files.data_directory_lock import DataDirectoryLock


class WebLauncher:
    """
    Starts the web server and, when asked, opens the user interface in the default browser.

    The server listens on the loopback interface by default, so only this machine can reach it; on a remote machine,
    forward the port over SSH (``ssh -L 8000:localhost:8000 host``) instead of listening on every interface. The
    printed address carries an access token, created for this run unless one is given; only browsers that opened it can
    use the server. Pages of the embedding origins may show the interface in a frame, e.g. a GIS application opening
    pictures in a window of its own page.

    The data directory is locked and the port taken before anything is loaded, so a second start never touches the data
    of a running server. Responses still being sent when the server is stopped, such as a video the browser buffers,
    are given ``SHUTDOWN_GRACE_SECONDS``.
    """

    SHUTDOWN_GRACE_SECONDS: ClassVar[int] = 3
    LISTEN_BACKLOG: ClassVar[int] = 2048
    BROWSER_DELAY_SECONDS: ClassVar[float] = 1.0
    COOKIE_NAME_PREFIX: ClassVar[str] = "ovir_gui_token_"

    def __init__(
        self,
        host: str,
        port: int,
        is_browser_opened: bool,
        data_directory: Path,
        embed_origins: Sequence[str],
        access_token: str | None,
        root_directories: Sequence[Path] = (),
    ) -> None:
        """
        Check the embedding origins and choose the access token.

        Parameters
        ----------
        host : str
            Interface to listen on, e.g. ``127.0.0.1`` or ``0.0.0.0``.
        port : int
            Port to listen on.
        is_browser_opened : bool
            Whether to open the user interface in the default browser once the server runs.
        data_directory : Path
            Directory keeping classes, results, uploads and the session.
        embed_origins : Sequence[str]
            Origins of the pages allowed to show the interface in a frame, e.g. ``http://localhost:3000``.
        access_token : str | None
            Secret of the printed address; a new one for this run when ``None``.
        root_directories : Sequence[Path], optional
            Folders the browser is limited to listing, opening and exporting into; every folder when empty.

        Raises
        ------
        LaunchError
            If an embedding origin is not an ``http`` or ``https`` origin.
        """
        self._host: str = host
        self._port: int = port
        self._is_browser_opened: bool = is_browser_opened
        self._data_directory: Path = data_directory
        self._is_data_directory_new: bool = not data_directory.is_dir()
        try:
            self._embedding_policy: EmbeddingPolicy = EmbeddingPolicy.of(embed_origins)
        except ValueError as error:
            raise LaunchError(str(error)) from error
        self._access_token: str = AccessGuard.new_token() if access_token is None else access_token
        self._root_directories: tuple[Path, ...] = tuple(root_directories)

    @property
    def url(self) -> str:
        """
        Address of the user interface.

        Returns
        -------
        str
            ``http://<host>:<port>/?token=<access token>``, naming ``localhost`` when listening on every interface.
        """
        shown_host: str = "localhost" if self._host in {"0.0.0.0", "::"} else self._host
        token: str = quote(self._access_token, safe="")
        return f"{self._origin_of(shown_host)}/?{AccessGuard.TOKEN_PARAMETER}={token}"

    @property
    def notices(self) -> tuple[str, ...]:
        """
        What is printed under the address at start.

        Returns
        -------
        tuple[str, ...]
            Where the data is kept, a warning when other computers can reach the server, and the root folders when the
            browser is limited.
        """
        notices: list[str] = [f"Classes, results and uploads are kept in {self._data_directory}"]
        if self._is_data_directory_new:
            notices.append(
                "  This folder is new. To find earlier results, start from the folder used then or name its data "
                + "directory with --data-dir."
            )
        if not self._is_loopback(self._host):
            notices.append(
                "\n".join(
                    (
                        f"Warning: other computers can reach OVIR on {self._host}, over plain HTTP.",
                        "  Anyone with the address above can browse and open the server's files and export into its "
                        + "folders.",
                        f"  Prefer SSH port forwarding (ssh -L {self._port}:localhost:{self._port} <host>), "
                        + "or limit the folders with --root.",
                    )
                )
            )
        if self._root_directories:
            folders: str = ", ".join(str(directory) for directory in self._root_directories)
            notices.append(f"Only these folders can be browsed, opened and exported to: {folders}")
        return tuple(notices)

    def run(self, initial_paths: Sequence[Path]) -> None:
        """
        Serve until interrupted.

        Parameters
        ----------
        initial_paths : Sequence[Path]
            Images, videos or directories opened at start; without any, the media of the last session are opened again.

        Raises
        ------
        LaunchError
            If another server uses the data directory or the address.
        """
        with DataDirectoryLock(self._data_directory).held():
            self._serve(self._listening_sockets(), initial_paths)

    def _serve(self, listening_sockets: list[socket.socket], initial_paths: Sequence[Path]) -> None:
        print("Probing devices and model presets ...", flush=True)
        application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(self._data_directory),
            initial_paths,
            Path.cwd(),
            self._access_token,
            f"{self.COOKIE_NAME_PREFIX}{self._port}",
            self._embedding_policy,
            root_directories=self._root_directories,
        )
        print(f"OVIR is running at {self.url}", flush=True)
        for notice in self.notices:
            print(notice, flush=True)
        if self._is_browser_opened and self._is_page_opened:
            print("If the browser opens without showing OVIR, open the address above in it.", flush=True)
        if self._embedding_policy.is_embedding_allowed:
            print(f"Pages of {', '.join(self._embedding_policy.parent_origins)} may embed it.", flush=True)
        server: uvicorn.Server = uvicorn.Server(
            uvicorn.Config(
                application.build(), log_level="warning", timeout_graceful_shutdown=self.SHUTDOWN_GRACE_SECONDS
            )
        )
        with contextlib.suppress(KeyboardInterrupt), self._opening_browser():
            server.run(listening_sockets)
        if not server.started:
            sys.exit(1)

    @contextlib.contextmanager
    def _opening_browser(self) -> Generator[None]:
        """Open the interface soon after the server starts, when asked to, unless the server stops before."""
        if not self._is_browser_opened:
            yield
            return
        with self._browser_address() as address:
            timer: Timer = Timer(self.BROWSER_DELAY_SECONDS, webbrowser.open, args=(address,))
            timer.daemon = True
            timer.start()
            try:
                yield
            finally:
                timer.cancel()

    @property
    def _is_page_opened(self) -> bool:
        """Whether the browser gets a page instead of the address, which some, e.g. sandboxed ones, cannot read."""
        return platform.system() == "Linux"

    @contextlib.contextmanager
    def _browser_address(self) -> Generator[str]:
        """Give what the browser is started with: where other users can see it, a page leading to the address."""
        if not self._is_page_opened:
            yield self.url
            return
        with AddressPage.written(self.url, self._data_directory) as page:
            yield page.resolve().as_uri()

    @staticmethod
    def _is_loopback(host: str) -> bool:
        """Whether only this machine can reach the host, e.g. ``127.0.0.1``, ``::1`` or ``localhost``."""
        if host.lower() == "localhost":
            return True
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:
            return False

    def _listening_sockets(self) -> list[socket.socket]:
        """One socket per address of the host, e.g. of both IP versions for ``localhost``."""
        listening: list[socket.socket] = []
        try:
            addresses: set[tuple[socket.AddressFamily, str]] = {
                (family, str(address[0]))
                for family, _, _, _, address in socket.getaddrinfo(
                    self._host, self._port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE
                )
            }
            for family, address in addresses:
                listening.append(
                    socket.create_server((address, self._port), family=family, backlog=self.LISTEN_BACKLOG)
                )
        except OSError as error:
            for opened in listening:
                opened.close()
            raise LaunchError(
                f"Cannot listen on {self._origin_of(self._host)}: {error.strerror}. "
                + "If another program uses the port, choose another one with --port."
            ) from error
        return listening

    def _origin_of(self, host: str) -> str:
        return f"http://[{host}]:{self._port}" if ":" in host else f"http://{host}:{self._port}"
