import io
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import ExifTags, Image, ImageOps

from ovir_gui.data_types import ImageSize
from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.media import FrameKey, LoadedImage, PictureLoader, PictureTooLargeError
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.web.previews.cache import PicturePreviewCache
from ovir_gui.web.previews.image import ImagePreview
from ovir_gui.web.previews.key import PreviewKey
from ovir_gui.web.previews.latest import LatestPreviews
from ovir_gui.web.previews.picture_info import PictureInfo
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"


class TestPicturePreviews:
    """
    Pictures are sent in the size asked for, again only when they changed, and one that cannot be read breaks nothing
    but itself.
    """

    @pytest.fixture
    def photo_path(self, tmp_path: Path) -> Path:
        path: Path = tmp_path / "photo.jpg"
        Image.new("RGB", (800, 600), "red").save(path)
        return path

    @pytest.fixture
    def large_path(self, tmp_path: Path) -> Path:
        path: Path = tmp_path / "orthophoto.png"
        Image.new("RGB", (1200, 1000)).save(path)
        return path

    def _client(self, tmp_path: Path, paths: list[Path]) -> TestClient:
        availability: DeviceAvailability = DeviceAvailability(is_cuda_available=False, is_mps_available=False)
        application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), availability),
            WorkspaceStores.in_directory(tmp_path / "data"),
            paths,
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
            session=FakeRecognizerSession(),
        )
        return TestClient(application.build(), raise_server_exceptions=False)

    @pytest.fixture
    def client(self, tmp_path: Path, photo_path: Path) -> Iterator[TestClient]:
        with self._client(tmp_path, [photo_path]) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            yield client

    @pytest.mark.parametrize(("mode", "is_adjusted"), [("I;16", True), ("L", False)])
    def test_state_tells_whether_the_brightness_was_adjusted(
        self, tmp_path: Path, mode: str, is_adjusted: bool
    ) -> None:
        path: Path = tmp_path / "gray.png"
        Image.new(mode, (40, 30), 100).save(path)
        with self._client(tmp_path, [path]) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            current: dict[str, object] = client.get("/api/state").json()["current"]
        assert current["error"] is None
        assert current["is_brightness_adjusted"] is is_adjusted

    def test_thumbnail_has_the_size_asked_for(self, client: TestClient, photo_path: Path) -> None:
        thumbnail: Response = client.get("/api/media/image", params={"path": str(photo_path), "max_side": 100})
        viewer: Response = client.get("/api/media/image", params={"path": str(photo_path)})
        assert Image.open(io.BytesIO(thumbnail.content)).size == (100, 75)
        assert Image.open(io.BytesIO(viewer.content)).size == (800, 600)

    @pytest.mark.parametrize("max_side", [63, 4097])
    def test_size_outside_the_range_is_refused(self, client: TestClient, photo_path: Path, max_side: int) -> None:
        response: Response = client.get("/api/media/image", params={"path": str(photo_path), "max_side": max_side})
        assert response.status_code == 422

    def test_unversioned_picture_is_sent_again_only_when_changed(self, client: TestClient, photo_path: Path) -> None:
        params: dict[str, str] = {"path": str(photo_path)}
        first: Response = client.get("/api/media/image", params=params)
        assert "no-cache" in first.headers["cache-control"]
        held: dict[str, str] = {"If-None-Match": first.headers["etag"]}
        unchanged: Response = client.get("/api/media/image", params=params, headers=held)
        assert unchanged.status_code == 304
        assert unchanged.content == b""
        Image.new("RGB", (640, 480), "blue").save(photo_path)
        changed: Response = client.get("/api/media/image", params=params, headers=held)
        assert changed.status_code == 200
        assert changed.headers["etag"] != first.headers["etag"]

    def test_versioned_picture_is_kept_by_the_browser(self, client: TestClient, photo_path: Path) -> None:
        response: Response = client.get("/api/media/image", params={"path": str(photo_path), "v": "1-2"})
        assert "max-age" in response.headers["cache-control"]
        assert "etag" not in response.headers

    def test_too_large_picture_is_reported_and_breaks_nothing_else(
        self, tmp_path: Path, photo_path: Path, large_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Above twice its limit Pillow refuses the file itself.
        monkeypatch.setattr(LoadedImage, "MAXIMUM_PIXEL_COUNT", 500_000)
        monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 500_000)
        for paths in ([large_path, photo_path], []):
            with self._client(tmp_path, paths) as client:
                _ = client.get(f"/?token={ACCESS_TOKEN}")
                state: Response = client.get("/api/state")
                assert state.status_code == 200
                assert "too large" in state.json()["current"]["error"]
                assert state.json()["current"]["width"] is None
                picture: Response = client.get("/api/media/image", params={"path": str(large_path)})
                assert picture.status_code == 400
                assert "too large" in picture.json()["detail"]
                assert client.get("/api/media/image", params={"path": str(photo_path)}).status_code == 200

    def test_picture_just_above_the_limit_is_refused(self, large_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(LoadedImage, "MAXIMUM_PIXEL_COUNT", 1_100_000)
        with pytest.raises(PictureTooLargeError, match="1 megapixels"):
            _ = LoadedImage.open(large_path)

    def test_orthophoto_above_the_limit_of_pillow_is_read(self, tmp_path: Path) -> None:
        path: Path = tmp_path / "orthophoto.png"
        Image.new("1", (14_000, 14_000)).save(path)
        with LoadedImage.opened(path) as opened:
            assert opened.size == (14_000, 14_000)

    def test_latest_previews_stay_within_their_bytes(self) -> None:
        previews: LatestPreviews = LatestPreviews(25)
        keys: list[PreviewKey] = [PreviewKey(Path("a.mp4"), "1", index, 64) for index in range(3)]
        for key in keys[:2]:
            previews.add(key, ImagePreview(bytes(10), "image/jpeg"))
        assert previews.get(keys[0]) is not None
        previews.add(keys[2], ImagePreview(bytes(10), "image/jpeg"))
        assert previews.get(keys[1]) is None
        assert previews.get(keys[0]) is not None

    def test_too_large_picture_fails_alone_when_pictures_are_loaded(
        self, photo_path: Path, large_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Recognition and export read every picture this way."""
        monkeypatch.setattr(LoadedImage, "MAXIMUM_PIXEL_COUNT", 1_000_000)

        too_large, photo = PictureLoader({}).load([FrameKey(large_path), FrameKey(photo_path)])

        assert isinstance(too_large.image_or_error, PictureTooLargeError)
        assert isinstance(photo.image_or_error, Image.Image)


class TestTurnedPictures:
    """Pictures are shown and recognized upright, and as stored when their EXIF block is damaged."""

    @pytest.mark.parametrize("suffix", ["png", "webp"])
    def test_damaged_exif_leaves_the_picture_as_stored(self, tmp_path: Path, suffix: str) -> None:
        path: Path = tmp_path / f"damaged.{suffix}"
        Image.new("RGB", (40, 30), "red").save(path, exif=b"Exif\x00\x00not an exif block")
        info: PictureInfo = PicturePreviewCache().info_of(path)
        assert (info.width, info.height) == (40, 30)
        assert LoadedImage.open(path).image.size == (40, 30)

    def test_picture_is_turned_when_another_exif_entry_is_damaged(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        path: Path = tmp_path / "turned.jpg"
        exif: Image.Exif = Image.Exif()
        exif[ExifTags.Base.Orientation] = 6
        Image.new("RGB", (40, 30), "red").save(path, exif=exif)

        def fail(_: Image.Exif, offset: int = 8) -> bytes:
            raise ValueError("damaged entry")

        monkeypatch.setattr(Image.Exif, "tobytes", fail)
        assert LoadedImage.open(path).image.size == (30, 40)

    def test_large_pictures_are_decoded_in_turn_for_their_info(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        paths: list[Path] = [tmp_path / f"{index}.png" for index in range(4)]
        for path in paths:
            Image.new("RGB", (40, 30)).save(path)
        monkeypatch.setattr(PicturePreviewCache, "LARGE_PIXEL_COUNT", 100)
        running: list[int] = []
        largest_counts: list[int] = []
        read = LoadedImage.upright_size_of

        def counted(source: Image.Image) -> ImageSize:
            running.append(1)
            largest_counts.append(len(running))
            time.sleep(0.02)
            size: ImageSize = read(source)
            _ = running.pop()
            return size

        monkeypatch.setattr(LoadedImage, "upright_size_of", counted)
        with ThreadPoolExecutor(4) as threads:
            assert len(list(threads.map(PicturePreviewCache().info_of, paths))) == 4
        assert max(largest_counts) == 1

    @pytest.mark.parametrize("orientation", range(1, 9))
    def test_every_orientation_is_turned_as_pillow_does(self, tmp_path: Path, orientation: int) -> None:
        path: Path = tmp_path / "turned.png"
        exif: Image.Exif = Image.Exif()
        exif[ExifTags.Base.Orientation] = orientation
        pixels: np.ndarray = np.arange(6 * 4 * 3, dtype=np.uint8).reshape(4, 6, 3)
        Image.fromarray(pixels).save(path, exif=exif)
        with Image.open(path) as stored:
            expected: Image.Image = ImageOps.exif_transpose(stored)
        assert np.array_equal(np.asarray(LoadedImage.open(path).image), np.asarray(expected))

    @pytest.mark.parametrize("suffix", ["jpg", "png", "tif"])
    @pytest.mark.parametrize("mode", ["RGB", "L"])
    def test_turned_picture_is_upright(self, tmp_path: Path, suffix: str, mode: str) -> None:
        path: Path = tmp_path / f"turned.{suffix}"
        stored: Image.Image = Image.new(mode, (40, 30), "black")
        stored.paste("white", (0, 0, 40, 15))
        exif: Image.Exif = Image.Exif()
        exif[ExifTags.Base.Orientation] = 6
        stored.save(path, exif=exif)
        info: PictureInfo = PicturePreviewCache().info_of(path)
        upright: Image.Image = LoadedImage.open(path).image
        assert (info.width, info.height) == upright.size == (30, 40)
        pixels: np.ndarray = np.asarray(upright.convert("L"))
        assert pixels[:, 16:].min() > 200
        assert pixels[:, :14].max() < 50
