from collections.abc import Sequence

from open_vocabulary_segmentation import (
    ObjectPrompt,
    ObjectTracker,
    ObjectTrackerLoader,
    ObjectTrackingSession,
    TrackedFrame,
)

from ....data_types import ImageSize
from ....media import KeyedPicture
from ....prompting import LabeledPrompt, ObjectMark
from ....results import FrameResult
from ...recognition_parts.mask_instance_collector import MaskInstanceCollector
from ...recognition_parts.object_prompt_builder import ObjectPromptBuilder
from ...recognition_parts.stream_position import StreamPosition
from ..recognizer import Recognizer
from .recognition_model import ObjectTrackingModel


class ObjectTrackingRecognizer(Recognizer[ObjectTrackingModel]):
    """
    Loaded video object tracker following the marked objects through the frames it is handed in order.

    A streaming session starts at the first marked frame of a video, so earlier frames are answered empty without
    running the model, and takes the marks of every later frame as corrections. Each object is reported under the
    class of its marks.
    """

    def __init__(self, model: ObjectTrackingModel) -> None:
        """
        Load the tracker.

        Parameters
        ----------
        model : ObjectTrackingModel
            Settings to load.
        """
        super().__init__(model, ObjectTrackingModel)
        self._tracker: ObjectTracker = ObjectTrackerLoader.load(model.settings)
        self._prompts: ObjectPromptBuilder = ObjectPromptBuilder(ObjectTrackingModel.SUPPORTED_ELEMENTS)
        self._stream: ObjectTrackingSession | None = None
        self._position: StreamPosition = StreamPosition()

    def _apply_model(self) -> None:
        pass

    def recognize(self, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        """Follow the marked objects through some frames in order."""
        return [self._track(picture, prompt) for picture in pictures]

    def _track(self, picture: KeyedPicture, prompt: LabeledPrompt) -> FrameResult:
        if not self._position.is_continued_by(picture.frame_key, prompt):
            self._stream = None
        self._position.advance(picture.frame_key, prompt)
        image_size: ImageSize = ImageSize.from_image(picture.image)
        frame_prompts: dict[int, ObjectPrompt] = {}
        for mark in prompt.frame_prompt_of(picture.frame_key).marks:
            object_prompt: ObjectPrompt | None = self._prompts.build(mark)
            if object_prompt is not None:
                frame_prompts[mark.object_id] = object_prompt
        if self._stream is None:
            if not frame_prompts:
                return MaskInstanceCollector(image_size).result()
            self._stream = self._tracker.start_stream()
        tracked: TrackedFrame = self._stream.track_next(picture.image, frame_prompts or None)
        class_names: dict[int, str] = {mark.object_id: mark.class_name for mark in self._media_marks(picture, prompt)}
        visible: TrackedFrame = tracked.visible_objects(self._model.minimum_presence)
        collector: MaskInstanceCollector = MaskInstanceCollector(image_size)
        for mask, object_id, presence in zip(
            visible.masks, visible.object_ids.tolist(), visible.presence_scores.tolist(), strict=True
        ):
            if object_id in class_names:
                collector.add(mask, class_names[object_id], f"object {object_id}", presence)
        return collector.result()

    @staticmethod
    def _media_marks(picture: KeyedPicture, prompt: LabeledPrompt) -> tuple[ObjectMark, ...]:
        return prompt.picture_prompts.get_media_prompt(picture.frame_key.path).marks
