from collections.abc import Sequence

from open_vocabulary_segmentation import (
    ConceptFrame,
    ConceptTracker,
    ConceptTrackerLoader,
    ConceptTrackingSession,
    Prompt,
)

from ....data_types import ImageSize
from ....media import KeyedPicture
from ....prompting import LabeledPrompt
from ....results import FrameResult
from ...recognition_parts.detector_prompt_builder import DetectorPromptBuilder
from ...recognition_parts.marked_object_recognizer import MarkedObjectRecognizer
from ...recognition_parts.mask_instance_collector import MaskInstanceCollector
from ...recognition_parts.stream_position import StreamPosition
from ..object_tracking.recognition_model import ObjectTrackingModel
from ..object_tracking.recognizer import ObjectTrackingRecognizer
from ..recognizer import Recognizer
from .recognition_model import ConceptTrackingModel


class ConceptTrackingRecognizer(Recognizer[ConceptTrackingModel]):
    """
    Loaded SAM 3 concept tracker.

    It detects and follows the instances of the phrases and reference images through the frames it is handed in
    order; the query label of each instance names its track.

    A model taking object marks also follows the objects marked on the video with its object tracker and reports them
    with the detected instances. The object tracker is loaded the first time a video holding a mark is tracked, as it
    takes about as much memory again.
    """

    def __init__(self, model: ConceptTrackingModel) -> None:
        """
        Load the tracker.

        Parameters
        ----------
        model : ConceptTrackingModel
            Settings to load.
        """
        super().__init__(model, ConceptTrackingModel)
        self._tracker: ConceptTracker = ConceptTrackerLoader.load(model.settings)
        self._prompts: DetectorPromptBuilder = DetectorPromptBuilder()
        self._stream: ConceptTrackingSession | None = None
        self._position: StreamPosition = StreamPosition()
        self._marked_object_recognizer: MarkedObjectRecognizer[ObjectTrackingModel] = MarkedObjectRecognizer(
            model.mark_model, ObjectTrackingRecognizer
        )

    def _apply_model(self) -> None:
        # The settings are adopted before every mini-batch; the tracks of a running stream last while they stay equal.
        if self._tracker.settings != self._model.settings:
            self._tracker.settings = self._model.settings
            self._stream = None
            self._position.reset()
        self._marked_object_recognizer.adopt(self._model.mark_model)

    def recognize(self, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        """Follow the instances of the prompt and the marked objects through some frames in order."""
        results: list[FrameResult] = []
        for picture in pictures:
            result: FrameResult = self._track(picture, prompt)
            if prompt.picture_prompts.get_media_prompt(picture.frame_key.path).marks:
                result = self._marked_object_recognizer.added_to(result, picture, prompt)
            results.append(result)
        return results

    def _track(self, picture: KeyedPicture, prompt: LabeledPrompt) -> FrameResult:
        image_size: ImageSize = ImageSize.from_image(picture.image)
        if not prompt.classes:
            return MaskInstanceCollector(image_size).result()
        if self._stream is None or not self._position.is_continued_by(picture.frame_key, prompt):
            library_prompt: Prompt = self._prompts.build(prompt)
            self._stream = self._tracker.start_stream(library_prompt)
        self._position.advance(picture.frame_key, prompt)
        frame: ConceptFrame = self._stream.track_next(picture.image)
        prompt_labels: tuple[str, ...] = prompt.prompt_labels
        collector: MaskInstanceCollector = MaskInstanceCollector(image_size)
        class_ids: list[int] = [int(class_id) for class_id in frame.instances.class_ids]
        query_ids: list[int] = [int(query_id) for query_id in frame.instances.query_ids]
        for mask, class_id, query_id, confidence, track_id in zip(
            frame.instances.masks,
            class_ids,
            query_ids,
            frame.instances.confidences.tolist(),
            frame.track_ids.tolist(),
            strict=True,
        ):
            collector.add(
                mask,
                frame.instances.class_names[class_id],
                f"{prompt_labels[query_id]} · track {track_id}",
                confidence,
            )
        return collector.result()
