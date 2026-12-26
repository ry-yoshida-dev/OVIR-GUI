from collections.abc import Sequence

import numpy as np
from open_vocabulary_detector import DetectionResult, OpenVocabularyDetector, Prompt

from ....data_types import ImageSize
from ....media import KeyedPicture
from ....prompting import LabeledPrompt
from ....results import FrameResult, PixelBox, RecognitionTask, RecognizedInstance
from ...recognition_parts.detector_prompt_builder import DetectorPromptBuilder
from ..recognizer import Recognizer
from .recognition_model import DetectionModel


class DetectionRecognizer(Recognizer[DetectionModel]):
    """Loaded ``open_vocabulary_detector`` detector."""

    def __init__(self, model: DetectionModel) -> None:
        """
        Load the detector.

        Parameters
        ----------
        model : DetectionModel
            Settings to load.
        """
        super().__init__(model, DetectionModel)
        self._detector: OpenVocabularyDetector = model.settings.build()
        self._prompts: DetectorPromptBuilder = DetectorPromptBuilder()

    def _apply_model(self) -> None:
        self._detector.settings = self._model.settings

    def recognize(self, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        """Detect the classes of the prompt in some pictures; boxes end at the edges of the picture."""
        library_prompt: Prompt = self._prompts.build(prompt)
        prompt_labels: tuple[str, ...] = prompt.prompt_labels
        results: list[DetectionResult] = self._detector.detect_images(
            [picture.image for picture in pictures], library_prompt
        )
        return [self._convert(result, prompt_labels) for result in results]

    @staticmethod
    def _convert(result: DetectionResult, prompt_labels: tuple[str, ...]) -> FrameResult:
        xyxy: list[list[float]] = np.asarray(result.xyxy, dtype=np.float64).reshape(-1, 4).tolist()
        class_ids: list[int] = [int(class_id) for class_id in result.class_ids.tolist()]
        query_ids: list[int] = [int(query_id) for query_id in result.query_ids.tolist()]
        confidences: list[float] = [float(confidence) for confidence in result.confidences.tolist()]
        image_size: ImageSize = ImageSize(width=result.image_size.width, height=result.image_size.height)
        # Models place boxes of objects cut off by the picture partly outside, which training tools refuse.
        boxes: list[PixelBox] = [PixelBox.of(corners).clipped_to(image_size) for corners in xyxy]
        return FrameResult(
            task=RecognitionTask.DETECTION,
            image_size=image_size,
            instances=tuple(
                RecognizedInstance(
                    class_name=result.class_names[class_ids[index]],
                    matched_prompt=prompt_labels[query_ids[index]],
                    confidence=confidences[index],
                    box=boxes[index],
                )
                for index in range(len(confidences))
                if boxes[index].area > 0.0
            ),
        )
