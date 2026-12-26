from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response

from ovir_gui.web.interface_files import InterfaceFiles


class TestInterfaceFiles:
    """
    Browsers keep the files named after their content and check the page with the server every time.
    """

    def test_only_hashed_files_are_kept(self, tmp_path: Path) -> None:
        (tmp_path / "assets").mkdir()
        _ = (tmp_path / "assets" / "index-abc.js").write_text("run()")
        _ = (tmp_path / "index.html").write_text("<!doctype html>")
        application: FastAPI = FastAPI()
        application.mount("/", InterfaceFiles(directory=tmp_path, html=True))
        with TestClient(application) as client:
            page: Response = client.get("/")
            assert page.headers["cache-control"] == "no-cache"
            unchanged: Response = client.get("/", headers={"If-None-Match": page.headers["etag"]})
            assert unchanged.status_code == 304
            assert unchanged.headers["cache-control"] == "no-cache"
            assert "immutable" in client.get("/assets/index-abc.js").headers["cache-control"]
            assert client.get("/assets/missing.js").status_code == 404
