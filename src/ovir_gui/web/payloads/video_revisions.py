import secrets
from collections.abc import Collection
from pathlib import Path

from ...media import MediaItem
from ...result_library import ResultCatalog
from ...workspace import Workspace
from .video_results_basis import VideoResultsBasis


class VideoRevisions:
    """
    Revisions of the results of every open video, telling browsers when to load them and which frames changed since.

    A revision joins the run of the server, the generation of what all frames depend on, such as the minimums, and the
    count of changes to the results of the video. Within a generation only the frames whose result changed differ.
    """

    def __init__(self) -> None:
        self._epoch: str = secrets.token_hex(4)
        self._generation: int = 0
        self._bases: dict[Path, tuple[VideoResultsBasis, int]] = {}

    def text_of(self, workspace: Workspace, item: MediaItem) -> str:
        """
        Revision of the results of a video as they are now.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.
        item : MediaItem
            Open video.

        Returns
        -------
        str
            Text that changes whenever the documents of its frames do.
        """
        catalog: ResultCatalog | None = workspace.read_model.shown_catalog()
        count: int = 0 if catalog is None else catalog.revision_of(item.path)
        return f"{self._epoch}.{self._generation_of(workspace, item)}.{count}"

    def frames_changed_since(self, workspace: Workspace, item: MediaItem, revision: str | None) -> list[int] | None:
        """
        Find the frames a browser holding the results of a revision needs.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.
        item : MediaItem
            Open video.
        revision : str | None
            Revision of the results the browser holds.

        Returns
        -------
        list[int] | None
            Frames in ascending order; ``None`` when the browser needs every frame.
        """
        catalog: ResultCatalog | None = workspace.read_model.shown_catalog()
        prefix, _, count = (revision or "").rpartition(".")
        if (
            catalog is None
            or prefix != f"{self._epoch}.{self._generation_of(workspace, item)}"
            or not count.isdecimal()
        ):
            return None
        return catalog.frames_changed_since(item.path, int(count))

    def forget_except(self, paths: Collection[Path]) -> None:
        """
        Forget the videos that are no longer open.

        Parameters
        ----------
        paths : Collection[Path]
            Open files.
        """
        self._bases = {path: known for path, known in self._bases.items() if path in paths}

    def _generation_of(self, workspace: Workspace, item: MediaItem) -> int:
        compared: ResultCatalog | None = workspace.read_model.compared_catalog()
        basis: VideoResultsBasis = VideoResultsBasis(
            task=workspace.task,
            review_filter=workspace.review.review_filter,
            shown_catalog=workspace.read_model.shown_catalog(),
            compared_catalog=compared,
            compared_revision=0 if compared is None else compared.revision_of(item.path),
            compared_profile=workspace.compared_profile,
            change_basis=workspace.read_model.change_basis(item),
        )
        known: tuple[VideoResultsBasis, int] | None = self._bases.get(item.path)
        if known is not None and known[0] == basis:
            return known[1]
        self._generation += 1
        self._bases[item.path] = (basis, self._generation)
        return self._generation
