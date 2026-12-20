import argparse
import tempfile
from pathlib import Path
from typing import ClassVar

import cv2
import numpy as np
import uvicorn
from fake_recognizer_session import FakeRecognizerSession

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores


class EndToEndServer:
    """
    Server of the browser tests in ``frontend/e2e``: the application with ``FakeRecognizerSession`` and generated
    images, keeping its data in a new temporary directory.

    The browser finds the images in the ``media`` folder of the working directory, which is where its file browser
    starts, and exports into the same directory.
    """

    HOST: ClassVar[str] = "127.0.0.1"
    COOKIE_NAME: ClassVar[str] = "ovir_gui_end_to_end"
    IMAGE_SIZES: ClassVar[dict[str, tuple[int, int]]] = {"a_first.png": (64, 48), "b_second.png": (80, 40)}

    def __init__(self, port: int, access_token: str) -> None:
        """
        Parameters
        ----------
        port : int
            Port to listen on, on the loopback interface.
        access_token : str
            Secret of the address the browser opens first.
        """
        self._port: int = port
        self._access_token: str = access_token

    def run(self) -> None:
        """Serve until interrupted, removing the temporary directory afterwards."""
        with tempfile.TemporaryDirectory(prefix="ovir_gui_e2e_") as directory_text:
            directory: Path = Path(directory_text).resolve()
            self._write_media(directory / "media")
            application: WebApplication = WebApplication(
                ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
                WorkspaceStores.in_directory(directory / "data"),
                [],
                directory,
                self._access_token,
                self.COOKIE_NAME,
                EmbeddingPolicy(),
                FakeRecognizerSession(),
            )
            print(f"Serving http://{self.HOST}:{self._port}/?token={self._access_token} from {directory}", flush=True)
            uvicorn.run(application.build(), host=self.HOST, port=self._port, log_level="warning")

    def _write_media(self, directory: Path) -> None:
        directory.mkdir()
        for position, (name, (width, height)) in enumerate(self.IMAGE_SIZES.items()):
            _ = cv2.imwrite(str(directory / name), np.full((height, width, 3), 40 + 50 * position, dtype=np.uint8))


if __name__ == "__main__":
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=EndToEndServer.__doc__)
    _ = parser.add_argument("--port", type=int, required=True, help="Port to listen on, on 127.0.0.1.")
    _ = parser.add_argument("--token", required=True, help="Access token of the address the browser opens first.")
    arguments: argparse.Namespace = parser.parse_args()
    EndToEndServer(int(arguments.port), str(arguments.token)).run()
