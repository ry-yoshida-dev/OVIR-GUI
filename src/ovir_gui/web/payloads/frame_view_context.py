from collections.abc import Callable
from dataclasses import dataclass

from ...inference import ModelProfile
from ...media import FrameKey
from ...result_library import ResultCatalog, StoredResult
from ...results import RecognitionTask
from ...review import ReviewFilter
from ...workspace import ResultChange, Workspace
from .frame_view import FrameView


@dataclass(frozen=True)
class FrameViewContext:
    """
    What the findings of every picture shown in one request are read with, gathered from the workspace once.

    It holds copies, so the pictures can be looked up on another thread.

    Attributes
    ----------
    task : RecognitionTask
        Current task.
    review_filter : ReviewFilter
        Minimums, acceptance and duplicate suppression deciding which findings pass.
    shown_catalog : ResultCatalog | None
        Results of the shown profile, ``None`` while none is shown.
    compared_catalog : ResultCatalog | None
        Results of the compared profile, ``None`` while none is compared.
    compared_profile : ModelProfile | None
        Profile compared with the shown one.
    change_of : Callable[[FrameKey, StoredResult], ResultChange] | None
        What changed since a picture was recognized with the shown profile, ``None`` while none is shown.
    """

    task: RecognitionTask
    review_filter: ReviewFilter
    shown_catalog: ResultCatalog | None
    compared_catalog: ResultCatalog | None
    compared_profile: ModelProfile | None
    change_of: Callable[[FrameKey, StoredResult], ResultChange] | None

    @classmethod
    def from_workspace(cls, workspace: Workspace) -> "FrameViewContext":
        """
        Context of the current state of a workspace.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.

        Returns
        -------
        FrameViewContext
            Catalogs, review filter and changes as they are now.
        """
        shown: ResultCatalog | None = workspace.read_model.shown_catalog()
        compared: ResultCatalog | None = workspace.read_model.compared_catalog()
        profile: ModelProfile | None = workspace.shown_profile
        return cls(
            task=workspace.task,
            review_filter=workspace.review.review_filter,
            shown_catalog=None if shown is None else shown.snapshot(),
            compared_catalog=None if compared is None else compared.snapshot(),
            compared_profile=workspace.compared_profile,
            change_of=None if profile is None else workspace.read_model.change_check(profile),
        )

    def view_of(self, frame_key: FrameKey) -> FrameView:
        """
        Gather what is shown over one picture.

        Parameters
        ----------
        frame_key : FrameKey
            Image or video frame.

        Returns
        -------
        FrameView
            Results of the shown and the compared profile displayed on the picture, as they are now.
        """
        displayed_key: FrameKey | None = (
            None if self.shown_catalog is None else self.shown_catalog.displayed_key(frame_key)
        )
        compared_key: FrameKey | None = (
            None if self.compared_catalog is None else self.compared_catalog.displayed_key(frame_key)
        )
        stored: StoredResult | None = (
            None if self.shown_catalog is None or displayed_key is None else self.shown_catalog.stored_of(displayed_key)
        )
        return FrameView(
            frame_key=frame_key,
            displayed_key=displayed_key,
            stored=stored,
            change=(
                None
                if self.change_of is None or displayed_key is None or stored is None
                else self.change_of(displayed_key, stored)
            ),
            compared_stored=(
                None
                if self.compared_catalog is None or compared_key is None
                else self.compared_catalog.stored_of(compared_key)
            ),
            compared_profile=self.compared_profile,
            task=self.task,
            review_filter=self.review_filter,
        )
