import argparse
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import ClassVar

from .launch_options import LaunchOptions
from .run_command_line import RunCommandLine
from .run_options import RunOptions


class CommandLine:
    """
    Arguments of the ``ovir-gui`` command, which starts the web server, or of ``ovir-gui run``.

    A first argument ``run`` selects the batch run, which recognizes and exports without the web server; any other
    arguments start the web server as before. A file or folder named ``run`` in the working directory is opened in
    the GUI when written ``./run``.

    The access token of the printed address can be fixed with the ``OVIR_GUI_TOKEN`` environment variable, so an
    application embedding the interface knows the address in advance; an environment variable is not listed with the
    process arguments.

    The ``cli`` package imports nothing heavy, so ``__main__`` can make FFmpeg available before torchcodec is imported.
    """

    RUN_COMMAND: ClassVar[str] = "run"
    DEFAULT_HOST: ClassVar[str] = "127.0.0.1"
    DEFAULT_DATA_DIRECTORY_NAME: ClassVar[str] = "ovir_gui_data"
    DEFAULT_PORT: ClassVar[int] = 8000
    TOKEN_VARIABLE: ClassVar[str] = "OVIR_GUI_TOKEN"
    MINIMUM_TOKEN_LENGTH: ClassVar[int] = 16

    def __init__(self) -> None:
        self._parser: argparse.ArgumentParser = argparse.ArgumentParser(
            prog="ovir-gui",
            description="Open-vocabulary image recognition GUI (classification, detection, segmentation) "
            + "for images and videos. Starts a web server.",
            epilog=f"'ovir-gui {self.RUN_COMMAND} --help' describes recognizing and exporting without the web server.",
        )
        self._parser.add_argument(
            "paths",
            nargs="*",
            type=Path,
            help="images, videos or folders to open; the last session is restored without any",
        )
        self._parser.add_argument(
            "--host",
            default=self.DEFAULT_HOST,
            help=f"interface the web server listens on (default {self.DEFAULT_HOST}; "
            + "0.0.0.0 exposes it to the network)",
        )
        self._parser.add_argument(
            "--root",
            action="append",
            default=[],
            type=Path,
            metavar="FOLDER",
            help="limit browsing, opening and exporting from the browser to this folder; repeat for several "
            + "(the paths given above and the last session are not limited)",
        )
        self._parser.add_argument(
            "--port",
            type=self._port,
            default=self.DEFAULT_PORT,
            help=f"port of the web server, from 1 to 65535 (default {self.DEFAULT_PORT})",
        )
        self._parser.add_argument(
            "--no-browser", action="store_true", help="do not open the interface in the default browser"
        )
        self._parser.add_argument(
            "--embed-origin",
            action="append",
            default=[],
            metavar="ORIGIN",
            help="origin of a page allowed to show the interface in a frame and drive it with postMessage, "
            + f"e.g. http://localhost:3000; repeat for several (fix the address with {self.TOKEN_VARIABLE})",
        )
        self._parser.add_argument(
            "--data-dir",
            type=Path,
            default=None,
            help="directory keeping classes, results and uploads "
            + f"(default {self.DEFAULT_DATA_DIRECTORY_NAME} in the folder it is started from)",
        )
        self._parser.add_argument(
            "--download-ffmpeg",
            action="store_true",
            help="download the FFmpeg shared libraries playing videos the browser cannot decode (Windows only)",
        )

    def parse(
        self, arguments: Sequence[str], environment: Mapping[str, str] | None = None
    ) -> LaunchOptions | RunOptions:
        """
        Read the command-line arguments.

        Parameters
        ----------
        arguments : Sequence[str]
            Arguments without the program name.
        environment : Mapping[str, str] | None, optional
            Environment variables; those of the process by default.

        Returns
        -------
        LaunchOptions | RunOptions
            Web server to start, or batch run when the first argument is ``run``.
        """
        if len(arguments) > 0 and arguments[0] == self.RUN_COMMAND:
            return RunCommandLine(self._default_data_directory()).parse(arguments[1:])
        namespace: argparse.Namespace = self._parser.parse_args(list(arguments))
        variables: Mapping[str, str] = os.environ if environment is None else environment
        access_token: str | None = variables.get(self.TOKEN_VARIABLE, "").strip() or None
        if access_token is not None and len(access_token) < self.MINIMUM_TOKEN_LENGTH:
            self._parser.error(f"{self.TOKEN_VARIABLE} must have at least {self.MINIMUM_TOKEN_LENGTH} characters")
        embed_origins: list[str] = namespace.embed_origin
        paths: list[Path] = namespace.paths
        host: str = namespace.host
        port: int = namespace.port
        is_browser_disabled: bool = namespace.no_browser
        data_directory: Path | None = namespace.data_dir
        is_ffmpeg_download_requested: bool = namespace.download_ffmpeg
        given_root_directories: list[Path] = namespace.root
        root_directories: list[Path] = [directory.expanduser().resolve() for directory in given_root_directories]
        for directory in root_directories:
            if not directory.is_dir():
                self._parser.error(f"--root {directory} is not a folder")
        return LaunchOptions(
            paths=tuple(paths),
            host=host,
            port=port,
            is_browser_opened=not is_browser_disabled,
            data_directory=(
                self._default_data_directory() if data_directory is None else data_directory.expanduser().resolve()
            ),
            embed_origins=tuple(embed_origins),
            access_token=access_token,
            is_ffmpeg_download_requested=is_ffmpeg_download_requested,
            root_directories=tuple(root_directories),
        )

    @classmethod
    def _default_data_directory(cls) -> Path:
        return Path.cwd() / cls.DEFAULT_DATA_DIRECTORY_NAME

    @staticmethod
    def _port(text: str) -> int:
        value: int = int(text)
        if not 1 <= value <= 65535:
            raise argparse.ArgumentTypeError(f"must be from 1 to 65535, got {value}")
        return value
