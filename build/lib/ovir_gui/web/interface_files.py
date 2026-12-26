import os
from typing import ClassVar, override

from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope


class InterfaceFiles(StaticFiles):
    """
    Files of the built user interface, served so that a browser never goes on with those of an earlier version.

    The files under ``assets`` are named after their content, so browsers keep them; every other file, the page
    naming them above all, is checked with the server each time.
    """

    ASSET_PREFIX: ClassVar[str] = "/assets/"
    KEPT: ClassVar[str] = "private, max-age=31536000, immutable"
    CHECKED: ClassVar[str] = "no-cache"

    @override
    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        """
        Answer with a file and how long browsers may keep it.

        Parameters
        ----------
        full_path : str | os.PathLike[str]
            File to send.
        stat_result : os.stat_result
            Its size and times.
        scope : Scope
            Request.
        status_code : int, optional
            Status of the answer.

        Returns
        -------
        Response
            The file, or that the copy of the browser is still current.
        """
        response: Response = super().file_response(full_path, stat_result, scope, status_code)
        path: object = scope.get("path")
        is_kept: bool = status_code == 200 and isinstance(path, str) and self.ASSET_PREFIX in path
        response.headers["Cache-Control"] = self.KEPT if is_kept else self.CHECKED
        return response
