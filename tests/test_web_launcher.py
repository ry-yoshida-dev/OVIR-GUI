import html
import os
import signal
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path
from queue import SimpleQueue
from urllib.parse import parse_qs, quote, urlsplit

import cv2
import numpy as np
import pytest

from ovir_gui.web import LaunchError, WebLauncher
from ovir_gui.web.server_files.data_directory_lock import DataDirectoryLock

TOKEN = "aB3+dE5/fG7&I9#K1%=="
START_TIMEOUT_SECONDS = 90.0
VIDEO_PADDING_BYTES = 40_000_000
SERVER_SCRIPT = """
import sys
from pathlib import Path
from ovir_gui.web import WebLauncher
WebLauncher("127.0.0.1", int(sys.argv[1]), False, Path(sys.argv[2]), (), "0123456789abcdef").run([Path(sys.argv[3])])
"""


class TestWebLauncher:
    """
    One server runs on a data directory, its address opens with any token, and it stops although a browser is still
    receiving a response.
    """

    @staticmethod
    def _launcher(data_directory: Path, port: int = 8000, host: str = "127.0.0.1") -> WebLauncher:
        return WebLauncher(host, port, False, data_directory, (), TOKEN)

    @staticmethod
    def _free_port() -> int:
        with socket.create_server(("127.0.0.1", 0)) as probe:
            port: int = probe.getsockname()[1]
            return port

    def test_token_survives_the_address(self, tmp_path: Path) -> None:
        assert parse_qs(urlsplit(self._launcher(tmp_path).url).query)["token"] == [TOKEN]

    def test_address_of_the_newer_ip_version_is_bracketed(self, tmp_path: Path) -> None:
        assert self._launcher(tmp_path, host="::1").url.startswith("http://[::1]:8000/")

    def test_data_directory_is_told_and_a_new_one_explained(self, tmp_path: Path) -> None:
        [told] = self._launcher(tmp_path).notices
        assert str(tmp_path) in told
        [_, explained] = self._launcher(tmp_path / "ovir_gui_data").notices
        assert "--data-dir" in explained

    def test_invalid_embedding_origin_is_explained(self, tmp_path: Path) -> None:
        with pytest.raises(LaunchError, match="localhost:3000"):
            _ = WebLauncher("127.0.0.1", 8000, False, tmp_path, ("localhost:3000",), None)

    def test_second_server_on_a_data_directory_is_refused(self, tmp_path: Path) -> None:
        with DataDirectoryLock(tmp_path).held(), pytest.raises(LaunchError, match="already running"):
            self._launcher(tmp_path).run([])

    def test_data_directory_is_free_again_after_its_server(self, tmp_path: Path) -> None:
        for _ in range(2):
            with DataDirectoryLock(tmp_path).held():
                pass

    def test_killed_process_releases_the_data_directory(self, tmp_path: Path) -> None:
        script: str = (
            "import sys, time; from pathlib import Path\n"
            + "from ovir_gui.web.server_files.data_directory_lock import DataDirectoryLock\n"
            + "with DataDirectoryLock(Path(sys.argv[1])).held():\n    print('held', flush=True); time.sleep(600)"
        )
        with subprocess.Popen(
            [sys.executable, "-c", script, str(tmp_path)], stdout=subprocess.PIPE, text=True
        ) as holder:
            assert holder.stdout is not None
            assert holder.stdout.readline() == "held\n"
            with pytest.raises(LaunchError), DataDirectoryLock(tmp_path).held():
                pass
            holder.kill()
        with DataDirectoryLock(tmp_path).held():
            pass

    def test_taken_port_leaves_the_data_untouched(self, tmp_path: Path) -> None:
        with socket.create_server(("127.0.0.1", 0)) as other:
            port: int = other.getsockname()[1]
            with pytest.raises(LaunchError, match="--port"):
                self._launcher(tmp_path / "data", port).run([tmp_path])
        assert [path.name for path in (tmp_path / "data").iterdir()] == [DataDirectoryLock.FILE_NAME]

    @pytest.mark.skipif(sys.platform == "win32", reason="Windows sends no SIGINT to one process")
    def test_server_stops_while_a_video_is_still_sent(self, tmp_path: Path) -> None:
        video_path: Path = tmp_path / "clip.mp4"
        writer: cv2.VideoWriter = cv2.VideoWriter(str(video_path), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (64, 48))
        for _ in range(3):
            writer.write(np.zeros((48, 64, 3), dtype=np.uint8))
        writer.release()
        with video_path.open("ab") as video:
            _ = video.write(VIDEO_PADDING_BYTES.to_bytes(4) + b"free" + bytes(VIDEO_PADDING_BYTES - 8))
        port: int = self._free_port()
        arguments: list[str] = [str(port), str(tmp_path / "data"), str(video_path)]
        offline: dict[str, str] = {**os.environ, "HF_HUB_OFFLINE": "1", "HF_HOME": str(tmp_path / "hub")}
        with subprocess.Popen([sys.executable, "-c", SERVER_SCRIPT, *arguments], env=offline) as server:
            try:
                with self._connected(port) as browser:
                    path: str = quote(str(video_path.resolve()), safe="")
                    request: str = f"GET /api/media/video?path={path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
                    browser.sendall(f"{request}Cookie: ovir_gui_token_{port}=0123456789abcdef\r\n\r\n".encode())
                    assert browser.recv(12) == b"HTTP/1.1 200"
                    server.send_signal(signal.SIGINT)
                    assert server.wait(WebLauncher.SHUTDOWN_GRACE_SECONDS + 20) == 0
            finally:
                server.kill()

    @staticmethod
    def _connected(port: int) -> socket.socket:
        deadline: float = time.monotonic() + START_TIMEOUT_SECONDS
        while True:
            try:
                return socket.create_connection(("127.0.0.1", port), timeout=START_TIMEOUT_SECONDS)
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.2)

    @pytest.mark.parametrize(("system", "is_page_opened"), [("Linux", True), ("Darwin", False), ("Windows", False)])
    def test_token_stays_out_of_the_program_list_of_linux(
        self, system: str, is_page_opened: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        opened: SimpleQueue[str] = SimpleQueue()
        monkeypatch.setattr("ovir_gui.web.launcher.platform.system", lambda: system)
        monkeypatch.setattr("ovir_gui.web.launcher.webbrowser.open", opened.put)
        monkeypatch.setattr(WebLauncher, "BROWSER_DELAY_SECONDS", 0.0)
        launcher: WebLauncher = WebLauncher("127.0.0.1", 8000, True, tmp_path, (), TOKEN)
        with launcher._opening_browser():
            address: str = opened.get(timeout=10.0)
            pages: list[Path] = list(tmp_path.glob("*.html"))
            assert [page.resolve().as_uri() for page in pages] == ([address] if is_page_opened else [])
            for page in pages:
                assert html.escape(launcher.url) in page.read_text("utf-8")
                if os.name == "posix":
                    assert stat.S_IMODE(page.stat().st_mode) == 0o600
        assert (address == launcher.url) is not is_page_opened
        assert list(tmp_path.glob("*.html")) == []
