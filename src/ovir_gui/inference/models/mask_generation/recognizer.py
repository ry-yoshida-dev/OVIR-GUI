from collections.abc import Sequence
from dataclasses import replace

from open_vocabulary_segmentation import AutomaticMaskGenerator, MaskGenerationResult, MaskGeneratorLoader

from ....media import KeyedPicture
from ....prompting import LabeledPrompt
from ....results import FrameResult
from ...recognition_parts.mask_instance_collector import MaskInstanceCollector
from ..recognizer import Recognizer
from .recognition_model import MaskGenerationModel


class MaskGenerationRecognizer(Recognizer[MaskGenerationModel]):
    """Loaded automatic mask generator; each region becomes an instance of ``MaskGenerationModel.REGION_CLASS_NAME``."""

    def __init__(self, model: MaskGenerationModel) -> None:
        """
        Load the promptable segmenter behind the generator.

        Parameters
        ----------
        model : MaskGenerationModel
            Settings to load.
        """
        super().__init__(model, MaskGenerationModel)
        self._generator: AutomaticMaskGenerator = MaskGeneratorLoader.load(model.settings)

    def _apply_model(self) -> None:
        self._generator = replace(self._generator, options=self._model.settings.options)

    def recognize(self, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        """Segment every region of some pictures, whatever the prompt."""
        results: list[MaskGenerationResult] = self._generator.generate_images([picture.image for picture in pictures])
        return [self._convert(result) for result in results]

    @staticmethod
    def _convert(result: MaskGenerationResult) -> FrameResult:
        collector: MaskInstanceCollector = MaskInstanceCollector(result.image_size)
        for region in result.sort_by_score():
            collector.add(
                region.mask,
                MaskGenerationModel.REGION_CLASS_NAME,
                MaskGenerationModel.PROMPT_LABEL,
                float(region.score),
            )
        return collector.result()
