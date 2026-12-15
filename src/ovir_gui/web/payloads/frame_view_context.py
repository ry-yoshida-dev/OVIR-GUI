from collections.abc import Callable
from dataclasses import dataclass

from ...inference import ModelProfile
from ...media import FrameKey
from ...prompting import PromptChange
from ...result_library import ResultCatalog
from ...results import RecognitionTask
from ...review import ReviewFilter
from ...workspace import Workspace
from .frame_view import FrameView


@dataclass(frozen=True)
class FrameViewContext:
    """
    What the findings of every picture shown in one request are read with, gathered from the workspace once.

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
    change_of : Callable[[FrameKey], PromptChange | None]
        How the classes changed since a picture was recognized with the shown profile.
    """

    task: RecognitionTask
    review_filter: ReviewFilter
    shown_catalog: ResultCatalog | None
    compared_catalog: ResultCatalog | None
    compared_profile: ModelProfile | None
    change_of: Callable[[FrameKey], PromptChange | None]

    @classmethod
    def of(cls, workspace: Workspace) -> "FrameViewContext":
        """
        Context of the current state of a workspace.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.

        Returns
        -------
        FrameViewContext
            Catalogs, review filter and prompt changes as they are now.
        """
        return cls(
            task=workspace.task,
            review_filter=workspace.review.review_filter,
            shown_catalog=workspace.read_model.shown_catalog(),
            compared_catalog=workspace.read_model.compared_catalog(),
            compared_profile=workspace.compared_profile,
            change_of=workspace.read_model.change_check(),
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
        return FrameView(
            frame_key=frame_key,
            displayed_key=displayed_key,
            stored=(
                None
                if self.shown_catalog is None or displayed_key is None
                else self.shown_catalog.stored_of(displayed_key)
            ),
            change=None if displayed_key is None else self.change_of(displayed_key),
            compared_result=(
                None
                if self.compared_catalog is None or compared_key is None
                else self.compared_catalog.result_of(compared_key)
            ),
            compared_profile=self.compared_profile,
            task=self.task,
            review_filter=self.review_filter,
        )
