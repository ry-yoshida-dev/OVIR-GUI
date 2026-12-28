from dataclasses import replace
from pathlib import Path
from typing import ClassVar
from unittest.mock import MagicMock

from ovir_gui.data_types import ImageSize
from ovir_gui.inference import ModelProfile
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptSignature, QueriedClass, QueryKind
from ovir_gui.result_library import ResultCatalog, ResultLibrary
from ovir_gui.results import FrameResult, RecognitionTask
from ovir_gui.workspace.review.profiles import ResultProfiles
from ovir_gui.workspace.working_state import WorkingState


class TestResultLibrary:
    """
    A profile stored before its model read object marks is described anew once it receives results.
    """

    FRAME_KEY: ClassVar[FrameKey] = FrameKey(Path("/media/clip.mp4"), 0)

    @staticmethod
    def profile(name: str, *kinds: QueryKind) -> ModelProfile:
        return ModelProfile(
            task=RecognitionTask.SEGMENTATION,
            backend="concept_tracker/sam3",
            model_name=name,
            weights_path="facebook/sam3",
            device="auto",
            precision="fp32",
            options=(),
            query_kinds=frozenset(kinds),
            is_sequential=True,
        )

    def test_added_profile_replaces_the_stored_query_kinds(self) -> None:
        library: ResultLibrary = ResultLibrary()
        stored: ModelProfile = self.profile("original", QueryKind.TEXT)
        other: ModelProfile = self.profile("other", QueryKind.TEXT)
        catalog: ResultCatalog = library.add(stored)
        _ = library.add(other)
        signature: PromptSignature = PromptSignature(
            (QueriedClass(name="car", phrases=frozenset({"car"}), reference_boxes=frozenset()),)
        )
        result: FrameResult = FrameResult(task=RecognitionTask.SEGMENTATION, image_size=ImageSize(width=4, height=4))
        library.record(stored, self.FRAME_KEY, result, signature, MediaStamp(0, 0))

        current: ModelProfile = replace(stored, query_kinds=frozenset({QueryKind.TEXT, QueryKind.MARK}))
        assert library.add(current) is catalog
        assert library.profiles == (stored, other)
        assert library.profile_of_key(stored.key).query_kinds == current.query_kinds
        assert self.FRAME_KEY in library.catalog_of(current)

    def test_starting_job_describes_the_shown_profile_anew(self) -> None:
        library: ResultLibrary = ResultLibrary()
        stored: ModelProfile = self.profile("original", QueryKind.TEXT)
        _ = library.add(stored)
        working: WorkingState = WorkingState()
        working.shown_profile = stored
        profiles: ResultProfiles = ResultProfiles(
            working=working,
            settings=MagicMock(),
            library=library,
            read_model=MagicMock(),
            planner=MagicMock(),
            notifier=MagicMock(),
            results_saver=MagicMock(),
            saved_results=MagicMock(),
            current_model=MagicMock(),
            interrupt_background=MagicMock(),
            resume_background=MagicMock(),
            stop_jobs_of=MagicMock(),
        )
        current: ModelProfile = replace(stored, query_kinds=frozenset({QueryKind.TEXT, QueryKind.MARK}))
        profiles.switch_to(current)
        assert working.shown_profile is current
