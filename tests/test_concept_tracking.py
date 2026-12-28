from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fake_object_tracking_recognizer import FakeObjectTrackingRecognizer
from open_vocabulary_segmentation import ConceptTrackerLoader
from PIL import Image

from ovir_gui.inference import ModelRegistry, PresetCatalog, RecognizerSession
from ovir_gui.inference.models.concept_tracking.recognition_model import ConceptTrackingModel
from ovir_gui.inference.models.concept_tracking.recognizer import ConceptTrackingRecognizer
from ovir_gui.inference.models.object_tracking.recognition_model import ObjectTrackingModel
from ovir_gui.media import FrameKey, KeyedPicture
from ovir_gui.prompting import LabeledPrompt, ObjectMark, PicturePrompts, PromptClass, PromptSignature
from ovir_gui.results import FrameResult, RecognitionTask

VIDEO: Path = Path("/media/clip.mp4")


class TestConceptTracking:
    """
    SAM 3 tracks the prompted classes and the marked objects of a video together, loading the object tracker only for
    videos holding marks, and follows them from one mini-batch to the next; no weights are loaded.
    """

    @pytest.fixture
    def model(self) -> ConceptTrackingModel:
        catalog: PresetCatalog = PresetCatalog.from_packages()
        concept: object = ModelRegistry.read_preset(
            catalog.preset(RecognitionTask.SEGMENTATION, "concept_tracker/sam3", "original")
        )
        tracker: object = ModelRegistry.read_preset(
            catalog.preset(RecognitionTask.SEGMENTATION, "tracker/sam3", "original")
        )
        assert isinstance(concept, ConceptTrackingModel)
        assert isinstance(tracker, ObjectTrackingModel)
        return concept.with_mark_model(tracker)

    @pytest.fixture
    def recognizer(self, model: ConceptTrackingModel, monkeypatch: pytest.MonkeyPatch) -> ConceptTrackingRecognizer:
        def no_tracker(settings: object) -> None:
            return None

        def tracked(recognizer: object, picture: KeyedPicture, prompt: LabeledPrompt) -> FrameResult:
            return FakeObjectTrackingRecognizer.result_of("person", 0.5)

        module: str = "ovir_gui.inference.models.concept_tracking.recognizer"
        monkeypatch.setattr(ConceptTrackerLoader, "load", no_tracker)
        monkeypatch.setattr(f"{module}.ConceptTrackingRecognizer._track", tracked)
        monkeypatch.setattr(f"{module}.ObjectTrackingRecognizer", FakeObjectTrackingRecognizer)
        monkeypatch.setattr(FakeObjectTrackingRecognizer, "loaded_count", 0)
        return ConceptTrackingRecognizer(model)

    @staticmethod
    def class_names(recognizer: ConceptTrackingRecognizer, marked_video: Path) -> list[list[str]]:
        prompt: LabeledPrompt = LabeledPrompt(
            classes=(),
            class_signature=PromptSignature(()),
            query_kinds=recognizer.model.supported_query_kinds,
            picture_prompts=PicturePrompts(
                marks=(ObjectMark(FrameKey(marked_video, 0), 1, "car", positive_points=((2.0, 2.0),)),)
            ),
            is_sequential=True,
        )
        frames: list[KeyedPicture] = [
            KeyedPicture(
                FrameKey(VIDEO, index),
                Image.new("RGB", (FakeObjectTrackingRecognizer.IMAGE_SIDE, FakeObjectTrackingRecognizer.IMAGE_SIDE)),
            )
            for index in range(2)
        ]
        return [
            [instance.class_name for instance in result.instances] for result in recognizer.recognize(frames, prompt)
        ]

    def test_prompted_and_marked_objects_are_reported_together(self, recognizer: ConceptTrackingRecognizer) -> None:
        assert self.class_names(recognizer, VIDEO) == [["car", "person"], ["car", "person"]]
        assert FakeObjectTrackingRecognizer.loaded_count == 1

    def test_object_tracker_is_not_loaded_without_marks(self, recognizer: ConceptTrackingRecognizer) -> None:
        assert self.class_names(recognizer, Path("/media/other.mp4")) == [["person"], ["person"]]
        assert FakeObjectTrackingRecognizer.loaded_count == 0

    @staticmethod
    def streamed_tracker(model: ConceptTrackingModel, monkeypatch: pytest.MonkeyPatch) -> MagicMock:
        tracker: MagicMock = MagicMock()
        tracker.settings = model.settings
        instances: MagicMock = tracker.start_stream.return_value.track_next.return_value.instances
        for values in (instances.class_ids, instances.query_ids, instances.confidences):
            values.tolist.return_value = []

        def load(settings: object) -> MagicMock:
            return tracker

        monkeypatch.setattr(ConceptTrackerLoader, "load", load)
        return tracker

    @staticmethod
    def recognize_frames(
        session: RecognizerSession, model: ConceptTrackingModel, prompt: LabeledPrompt, indices: range
    ) -> None:
        for index in indices:
            side: int = FakeObjectTrackingRecognizer.IMAGE_SIDE
            picture: KeyedPicture = KeyedPicture(FrameKey(VIDEO, index), Image.new("RGB", (side, side)))
            _ = session.recognize(model, [picture], prompt)

    @staticmethod
    def person_prompt(model: ConceptTrackingModel) -> LabeledPrompt:
        return LabeledPrompt(
            classes=(PromptClass(name="person", phrases=("person",), visual_examples=()),),
            class_signature=PromptSignature(()),
            query_kinds=model.supported_query_kinds,
            is_sequential=True,
        )

    def test_one_stream_follows_the_frames_of_a_job(
        self, model: ConceptTrackingModel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        tracker: MagicMock = self.streamed_tracker(model, monkeypatch)
        self.recognize_frames(RecognizerSession(), model, self.person_prompt(model), range(5))
        assert tracker.start_stream.call_count == 1
        assert tracker.start_stream.return_value.track_next.call_count == 5

    def test_other_settings_start_a_new_stream(
        self, model: ConceptTrackingModel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        tracker: MagicMock = self.streamed_tracker(model, monkeypatch)
        stricter: ConceptTrackingModel = ConceptTrackingModel(
            model.preset, replace(model.settings, confidence_threshold=0.9)
        )
        session: RecognizerSession = RecognizerSession()
        prompt: LabeledPrompt = self.person_prompt(model)
        self.recognize_frames(session, model, prompt, range(2))
        self.recognize_frames(session, stricter, prompt, range(2, 4))
        assert tracker.start_stream.call_count == 2
        assert tracker.settings == stricter.settings
