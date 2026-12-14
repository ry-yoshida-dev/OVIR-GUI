from collections.abc import Sequence
from dataclasses import replace

from open_vocabulary_segmentation import ConceptFrame, ConceptTracker, ConceptTrackingSession, Prompt

from ....media import KeyedPicture
from ....prompting import LabeledPrompt
from ....results import FrameResult, ImageSize, InstanceMask, RecognitionTask, RecognizedInstance
from ...execution.stream_position import StreamPosition
from ..detection.prompt_builder import DetectorPromptBuilder
from ..object_tracking.recognizer import ObjectTrackingRecognizer
from ..recognizer import Recognizer
from .recognition_model import ConceptTrackingModel


class ConceptTrackingRecognizer(Recognizer[ConceptTrackingModel]):
    """
    Loaded SAM 3 concept tracker detecting and following the instances of the phrases and reference images through
    the frames it is handed in order; the query label of each instance names its track.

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
        self._tracker: ConceptTracker = model.settings.build()
        self._prompts: DetectorPromptBuilder = DetectorPromptBuilder()
        self._stream: ConceptTrackingSession | None = None
        self._position: StreamPosition = StreamPosition()
        self._mark_recognizer: ObjectTrackingRecognizer | None = None

    def _apply_model(self) -> None:
        # The settings are adopted before every mini-batch; the tracks of a running stream last while they stay equal.
        if self._tracker.settings != self._model.settings:
            self._tracker.settings = self._model.settings
            self._stream = None
            self._position.reset()
        if self._model.mark_model is None:
            self._mark_recognizer = None
        elif self._mark_recognizer is not None:
            self._mark_recognizer.adopt(self._model.mark_model)

    def recognize(self, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        return [self._with_marked_objects(picture, self._track(picture, prompt), prompt) for picture in pictures]

    def _with_marked_objects(self, picture: KeyedPicture, result: FrameResult, prompt: LabeledPrompt) -> FrameResult:
        if self._model.mark_model is None or not prompt.picture_prompts.of_media(picture.frame_key.path).marks:
            return result
        if self._mark_recognizer is None:
            self._mark_recognizer = ObjectTrackingRecognizer(self._model.mark_model)
        marked: FrameResult = self._mark_recognizer.recognize([picture], prompt)[0]
        instances: list[RecognizedInstance] = sorted(
            (*result.instances, *marked.instances), key=lambda instance: -instance.confidence
        )
        return replace(result, instances=tuple(instances))

    def _track(self, picture: KeyedPicture, prompt: LabeledPrompt) -> FrameResult:
        image_size: ImageSize = ImageSize(width=picture.image.width, height=picture.image.height)
        if not prompt.classes:
            return FrameResult(task=RecognitionTask.SEGMENTATION, image_size=image_size)
        if self._stream is None or not self._position.is_continued_by(picture.frame_key, prompt):
            library_prompt: Prompt = self._prompts.build(prompt)
            self._stream = self._tracker.start_stream(library_prompt)
        self._position.advance(picture.frame_key, prompt)
        frame: ConceptFrame = self._stream.track_next(picture.image)
        prompt_labels: tuple[str, ...] = prompt.prompt_labels
        class_ids: list[int] = [int(class_id) for class_id in frame.instances.class_ids.tolist()]
        query_ids: list[int] = [int(query_id) for query_id in frame.instances.query_ids.tolist()]
        confidences: list[float] = [float(confidence) for confidence in frame.instances.confidences.tolist()]
        track_ids: list[int] = [int(track_id) for track_id in frame.track_ids.tolist()]
        instances: list[RecognizedInstance] = []
        for index, confidence in enumerate(confidences):
            mask: InstanceMask | None = InstanceMask.from_dense(frame.instances.masks[index])
            if mask is None:
                continue
            instances.append(
                RecognizedInstance(
                    class_name=frame.instances.class_names[class_ids[index]],
                    matched_prompt=f"{prompt_labels[query_ids[index]]} · track {track_ids[index]}",
                    confidence=confidence,
                    box=mask.box,
                    mask=mask,
                )
            )
        instances.sort(key=lambda instance: -instance.confidence)
        return FrameResult(task=RecognitionTask.SEGMENTATION, image_size=image_size, instances=tuple(instances))
