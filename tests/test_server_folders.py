from collections.abc import Iterator
from pathlib import Path

import pytest
from fake_recognizer_session import FakeRecognizerSession
from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image

from ovir_gui.cli import CommandLine, LaunchOptions, RunOptions
from ovir_gui.data_types import JsonObject
from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.media import MediaCollection
from ovir_gui.web import EmbeddingPolicy, WebApplication, WebLauncher
from ovir_gui.web.server_files.directory_browser import DirectoryBrowser
from ovir_gui.web.server_files.server_folders import ServerFolders
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
LAUNCH_TOKEN = "0123456789abcdef"
OUTSIDE_MESSAGE = "is outside the folders this server lets you use (--root)."


class TestServerFolders:
    """Root folders limit the folders the browser may use, with the upload directory always allowed."""

    @pytest.fixture
    def root(self, tmp_path: Path) -> Path:
        root: Path = tmp_path / "images"
        (root / "field").mkdir(parents=True)
        (tmp_path / "private").mkdir()
        return root

    def test_every_folder_may_be_used_without_roots(self, tmp_path: Path) -> None:
        folders: ServerFolders = ServerFolders(tmp_path)
        assert folders.contains(Path("/"))
        assert folders.start_directory == tmp_path.resolve()

    def test_only_the_roots_and_allowed_folders_may_be_used(self, tmp_path: Path, root: Path) -> None:
        folders: ServerFolders = ServerFolders(tmp_path, [root])
        folders.allow(tmp_path / "uploads")
        assert folders.contains(root.resolve() / "field")
        assert folders.contains((tmp_path / "uploads").resolve())
        assert not folders.contains((tmp_path / "private").resolve())
        assert not folders.contains(tmp_path.resolve())
        with pytest.raises(PermissionError, match="outside the folders"):
            _ = folders.resolved(str(root / ".." / "private"))

    def test_browsing_starts_in_the_first_root_outside_the_working_directory(self, tmp_path: Path, root: Path) -> None:
        assert ServerFolders(tmp_path, [root]).start_directory == root.resolve()
        assert ServerFolders(root / "field", [root]).start_directory == (root / "field").resolve()

    def test_the_listing_stops_at_the_root_and_hides_shortcuts_outside(self, tmp_path: Path, root: Path) -> None:
        browser: DirectoryBrowser = DirectoryBrowser(
            ServerFolders(tmp_path, [root]), {"Home": tmp_path, "Root folder": root}
        )
        at_root: JsonObject = browser.listing_of(None)
        assert at_root["path"] == str(root.resolve())
        assert at_root["parent"] is None
        assert at_root["shortcuts"] == [{"name": "Root folder", "path": str(root.resolve())}]
        assert browser.listing_of(root / "field")["parent"] == str(root.resolve())
        with pytest.raises(PermissionError):
            _ = browser.listing_of(tmp_path / "private")

    def test_entries_whose_name_is_not_unicode_are_only_counted(
        self, tmp_path: Path, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for name in ("good.png", "refused.png", "refused.txt"):
            _ = (root / name).write_bytes(b"")
        (root / "refused").mkdir()
        # Only Linux lets names that are not Unicode be created, so some are declared to be such.
        monkeypatch.setattr(MediaCollection, "is_nameable", lambda path: not path.name.startswith("refused"))
        listing: JsonObject = DirectoryBrowser(ServerFolders(tmp_path), {}).listing_of(root)
        assert listing["directories"] == ["field"]
        assert listing["files"] == [{"name": "good.png", "kind": "image"}]
        assert listing["unnameable_count"] == 2


class TestRootFolderRequests:
    """Requests naming paths outside the root folders are refused beside the control that sent them."""

    @pytest.fixture
    def root(self, tmp_path: Path) -> Path:
        root: Path = tmp_path / "images"
        root.mkdir()
        Image.new("RGB", (64, 48)).save(root / "inside.png")
        private: Path = tmp_path / "private"
        private.mkdir()
        Image.new("RGB", (64, 48)).save(private / "outside.png")
        return root

    @pytest.fixture
    def client(self, tmp_path: Path, root: Path) -> Iterator[TestClient]:
        availability: DeviceAvailability = DeviceAvailability(is_cuda_available=False, is_mps_available=False)
        application: WebApplication = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), availability),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
            session=FakeRecognizerSession(),
            root_directories=[root],
        )
        with TestClient(application.build(), raise_server_exceptions=False) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            yield client

    def test_paths_outside_the_root_are_refused(self, client: TestClient, tmp_path: Path) -> None:
        outside: str = str(tmp_path / "private")
        answers: list[Response] = [
            client.get("/api/files", params={"path": outside}),
            client.get("/api/export/folder", params={"path": outside}),
            client.post("/api/media/open", json={"paths": [f"{outside}/outside.png"]}),
            client.post("/api/references/drafts/path", json={"path": f"{outside}/outside.png"}),
        ]
        for answer in answers:
            assert answer.status_code == 400
            assert OUTSIDE_MESSAGE in answer.json()["detail"]

    def test_the_root_is_listed_and_opened(self, client: TestClient, root: Path) -> None:
        listing: JsonObject = client.get("/api/files").json()
        assert listing["path"] == str(root.resolve())
        assert listing["parent"] is None
        assert [shortcut["name"] for shortcut in listing["shortcuts"]] == ["Root folder", "Uploads"]
        assert client.post("/api/media/open", json={"paths": [str(root / "inside.png")]}).is_success

    def test_links_leading_outside_the_root_are_neither_listed_nor_opened(
        self, client: TestClient, tmp_path: Path, root: Path
    ) -> None:
        try:
            (root / "link.png").symlink_to(tmp_path / "private" / "outside.png")
            (root / "folder").symlink_to(tmp_path / "private", target_is_directory=True)
            (root / "within.png").symlink_to(root / "inside.png")
        except OSError:
            pytest.skip("links need a privilege here")
        listing: JsonObject = client.get("/api/files").json()
        assert listing["directories"] == []
        assert [file["name"] for file in listing["files"]] == ["inside.png", "within.png"]
        assert client.post("/api/media/open", json={"paths": [str(root)]}).is_success
        state: JsonObject = client.get("/api/state").json()
        assert [item["name"] for item in state["media"]] == ["inside.png"]
        assert "1 link leading outside the folders this server lets you use skipped" in str(state["warning"])

    def test_exports_are_proposed_inside_the_root(self, client: TestClient, root: Path) -> None:
        plan: JsonObject = client.get("/api/export/plan", params={"media": "image"}).json()
        assert Path(plan["default_directory"]).is_relative_to(root.resolve())


class TestRootFolderLaunch:
    """``--root`` is read and checked, and the start tells when other computers can reach the server."""

    def test_root_folders_are_read(self, tmp_path: Path) -> None:
        options: LaunchOptions | RunOptions = CommandLine().parse(
            ["--root", str(tmp_path), "--root", str(tmp_path)], {}
        )
        assert isinstance(options, LaunchOptions)
        assert options.root_directories == (tmp_path.resolve(), tmp_path.resolve())

    def test_a_root_that_is_not_a_folder_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(SystemExit):
            _ = CommandLine().parse(["--root", str(tmp_path / "missing")], {})

    @pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost"])
    def test_a_loopback_start_warns_of_nothing(self, tmp_path: Path, host: str) -> None:
        assert WebLauncher(host, 8000, False, tmp_path, (), LAUNCH_TOKEN).notices[1:] == ()

    @pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.20"])
    def test_a_network_start_warns(self, tmp_path: Path, host: str) -> None:
        [_, warning] = WebLauncher(host, 8123, False, tmp_path, (), LAUNCH_TOKEN).notices
        assert warning.startswith(f"Warning: other computers can reach OVIR on {host}, over plain HTTP.")
        assert "ssh -L 8123:localhost:8123" in warning

    def test_the_root_folders_are_told(self, tmp_path: Path) -> None:
        launcher: WebLauncher = WebLauncher("127.0.0.1", 8000, False, tmp_path, (), LAUNCH_TOKEN, [tmp_path])
        assert launcher.notices[1:] == (f"Only these folders can be browsed, opened and exported to: {tmp_path}",)
