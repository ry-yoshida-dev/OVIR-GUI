import errno
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response

from ovir_gui.data_types import JsonObject
from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.media import PlaybackProxyWriter, VideoInfo
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
FRAME_COUNT = 12
FRAME_WIDTH = 64
FRAME_HEIGHT = 48
PLAYBACK_TIMEOUT_SECONDS = 60.0


class TestMediaRoutes:
    """
    Videos are served to the browser with range requests, and only when they are open.
    """

    @pytest.fixture
    def media_directory(self, tmp_path: Path) -> Path:
        directory: Path = tmp_path / "media"
        directory.mkdir()
        writer: cv2.VideoWriter = cv2.VideoWriter(
            str(directory / "clip.mp4"), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (FRAME_WIDTH, FRAME_HEIGHT)
        )
        for index in range(FRAME_COUNT):
            writer.write(np.full((FRAME_HEIGHT, FRAME_WIDTH, 3), index * 10, dtype=np.uint8))
        writer.release()
        _ = cv2.imwrite(str(directory / "still.png"), np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8))
        return directory

    @pytest.fixture
    def client(self, tmp_path: Path, media_directory: Path) -> Iterator[TestClient]:
        availability: DeviceAvailability = DeviceAvailability.detect()
        application: FastAPI = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), availability),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [media_directory],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
        ).build()
        with TestClient(application) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            yield client

    def test_video_is_served_in_ranges(self, client: TestClient, media_directory: Path) -> None:
        video_path: Path = media_directory / "clip.mp4"
        response: Response = client.get(
            "/api/media/video", params={"path": str(video_path)}, headers={"Range": "bytes=0-99"}
        )
        assert response.status_code == 206
        assert response.headers["content-type"] == "video/mp4"
        assert response.content == video_path.read_bytes()[:100]

    def test_image_is_not_served_as_video(self, client: TestClient, media_directory: Path) -> None:
        response: Response = client.get("/api/media/video", params={"path": str(media_directory / "still.png")})
        assert response.status_code == 400

    def test_file_that_may_not_be_looked_at_is_reported_beside_the_opened_ones(
        self, client: TestClient, media_directory: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        added: Path = media_directory / "added.png"
        _ = cv2.imwrite(str(added), np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8))
        locked: Path = media_directory / "locked" / "b.png"
        is_directory: Callable[[Path], bool] = Path.is_dir

        def refuse(path: Path) -> bool:
            if path == locked:
                raise PermissionError(errno.EACCES, "Permission denied", str(path))
            return is_directory(path)

        monkeypatch.setattr(Path, "is_dir", refuse)
        response: Response = client.post("/api/media/open", json={"paths": [str(added), str(locked)]})
        assert response.status_code == 200
        assert response.json()["unopened_paths"] == [str(locked)]

    def test_closed_file_is_not_served(self, client: TestClient, tmp_path: Path) -> None:
        outside: Path = tmp_path / "outside.mp4"
        _ = outside.write_bytes(b"not open")
        response: Response = client.get("/api/media/video", params={"path": str(outside)})
        assert response.status_code == 400

    def test_unrecognized_video_has_no_frames(self, client: TestClient, media_directory: Path) -> None:
        video_path: Path = media_directory / "clip.mp4"
        response: Response = client.get("/api/video-frames", params={"path": str(video_path)})
        assert response.status_code == 200
        assert response.json()["path"] == str(video_path)
        assert response.json()["frames"] == []

    def test_playing_video_is_followed_by_automatic_inference(self, client: TestClient, media_directory: Path) -> None:
        video_path: str = str(media_directory / "clip.mp4")
        playing: Response = client.post("/api/media/show", json={"path": video_path, "frame": 2, "is_playing": True})
        assert playing.json() == {"is_following_playback": True}
        assert client.get("/api/state").json()["inference"]["is_following_playback"] is True
        paused: Response = client.post("/api/media/show", json={"path": video_path, "frame": 4})
        assert paused.json() == {"is_following_playback": False}
        assert client.get("/api/state").json()["inference"]["is_following_playback"] is False

    def test_playing_is_ignored_for_images(self, client: TestClient, media_directory: Path) -> None:
        _ = client.post("/api/media/show", json={"path": str(media_directory / "still.png"), "is_playing": True})
        assert client.get("/api/state").json()["inference"]["is_following_playback"] is False

    def test_requests_without_token_are_refused(self, media_directory: Path, client: TestClient) -> None:
        client.cookies.clear()
        response: Response = client.get("/api/media/video", params={"path": str(media_directory / "clip.mp4")})
        assert response.status_code == 403

    def test_playable_copy_replaces_the_served_video(
        self, client: TestClient, media_directory: Path, tmp_path: Path
    ) -> None:
        video_path: Path = media_directory / "clip.mp4"
        original: bytes = video_path.read_bytes()
        response: Response = client.post("/api/media/playback", json={"path": str(video_path)})
        assert response.status_code == 200
        deadline: float = time.monotonic() + PLAYBACK_TIMEOUT_SECONDS
        served: bytes = original
        while served == original and time.monotonic() < deadline:
            time.sleep(0.2)
            served = client.get("/api/media/video", params={"path": str(video_path)}).content
        assert served != original
        copies: list[Path] = list((tmp_path / "data" / "playback").glob("*.mp4"))
        assert len(copies) == 1
        assert copies[0].read_bytes() == served
        assert VideoInfo.probe(copies[0]).frame_count == FRAME_COUNT

    def test_failed_playable_copy_tells_why_and_is_retried(
        self, client: TestClient, media_directory: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        path: str = str(media_directory / "clip.mp4")

        def fail(*_: object) -> Path:
            raise OSError(errno.ENOSPC, "No space left on device", path)

        def settled() -> tuple[str, str | None]:
            deadline: float = time.monotonic() + PLAYBACK_TIMEOUT_SECONDS
            while time.monotonic() < deadline:
                current: JsonObject = client.get("/api/state").json()["current"]
                if current["playback"] != "preparing":
                    return current["playback"], current["playback_failure"]
                time.sleep(0.05)
            raise TimeoutError("the copy is still being made")

        assert client.post("/api/media/show", json={"path": path, "frame": 0}).is_success
        with monkeypatch.context() as patched:
            patched.setattr(PlaybackProxyWriter, "write", fail)
            assert client.post("/api/media/playback", json={"path": path}).is_success
            assert settled() == ("failed", "No space left on device")
        assert client.post("/api/media/playback", json={"path": path}).is_success
        assert settled() == ("ready", None)

    def test_image_has_no_playable_copy(self, client: TestClient, media_directory: Path) -> None:
        response: Response = client.post("/api/media/playback", json={"path": str(media_directory / "still.png")})
        assert response.status_code == 400
