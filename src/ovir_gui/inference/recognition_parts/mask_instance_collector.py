from ...data_types import BoolArray, ImageSize
from ...results import FrameResult, InstanceMask, RecognitionTask, RecognizedInstance


class MaskInstanceCollector:
    """Collects the masks a library model found on one picture into its ``FrameResult``, leaving out empty masks."""

    def __init__(self, image_size: ImageSize) -> None:
        """
        Start without instances.

        Parameters
        ----------
        image_size : ImageSize
            Size of the recognized picture.
        """
        self._image_size: ImageSize = image_size
        self._instances: list[RecognizedInstance] = []

    def add(self, mask: BoolArray, class_name: str, matched_prompt: str, confidence: float) -> None:
        """
        Add one mask, boxed by its pixels; an empty one is left out.

        Parameters
        ----------
        mask : BoolArray
            Pixels of the instance in the size of the picture, shape (H, W).
        class_name : str
            Class the instance is reported under.
        matched_prompt : str
            What the instance was found by.
        confidence : float
            Confidence in ``[0, 1]``.
        """
        compact_mask: InstanceMask | None = InstanceMask.from_dense(mask)
        if compact_mask is None:
            return
        self._instances.append(
            RecognizedInstance(
                class_name=class_name,
                matched_prompt=matched_prompt,
                confidence=confidence,
                box=compact_mask.box,
                mask=compact_mask,
            )
        )

    def result(self) -> FrameResult:
        """
        Build the result of the picture.

        Returns
        -------
        FrameResult
            Segmentation holding the added instances by descending confidence.
        """
        return FrameResult(
            task=RecognitionTask.SEGMENTATION,
            image_size=self._image_size,
            instances=tuple(sorted(self._instances, key=lambda instance: -instance.confidence)),
        )
