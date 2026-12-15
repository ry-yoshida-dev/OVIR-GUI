from typing import ClassVar

import numpy as np

from ovir_gui.data_types import ImageSize
from ovir_gui.inference.models.object_tracking.recognition_model import ObjectTrackingModel
from ovir_gui.media import KeyedPicture
from ovir_gui.prompting import LabeledPrompt
from ovir_gui.results import FrameResult, InstanceMask, RecognitionTask, RecognizedInstance


class FakeObjectTrackingRecognizer:
    """
    Answers every frame with one marked object, counting how often it is loaded.
    """

    IMAGE_SIDE: ClassVar[int] = 16

    loaded_count: ClassVar[int] = 0

    def __init__(self, model: ObjectTrackingModel) -> None:
        type(self).loaded_count += 1

    def recognize(self, pictures: list[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        """
        Find the marked object on every frame.

        Parameters
        ----------
        pictures : list[KeyedPicture]
            Frames with their keys.
        prompt : LabeledPrompt
            Ignored.

        Returns
        -------
        list[FrameResult]
            One car per frame.
        """
        return [self.result_of("car", 0.9) for _ in pictures]

    @classmethod
    def result_of(cls, class_name: str, confidence: float) -> FrameResult:
        """
        Result holding one object covering the whole frame.

        Parameters
        ----------
        class_name : str
            Class of the object.
        confidence : float
            Its confidence.

        Returns
        -------
        FrameResult
            Segmentation of a frame of ``IMAGE_SIDE`` pixels a side.
        """
        mask: InstanceMask | None = InstanceMask.from_dense(np.ones((cls.IMAGE_SIDE, cls.IMAGE_SIDE), dtype=np.bool_))
        assert mask is not None
        return FrameResult(
            task=RecognitionTask.SEGMENTATION,
            image_size=ImageSize(width=cls.IMAGE_SIDE, height=cls.IMAGE_SIDE),
            instances=(
                RecognizedInstance(
                    class_name=class_name, matched_prompt=class_name, confidence=confidence, box=mask.box, mask=mask
                ),
            ),
        )
