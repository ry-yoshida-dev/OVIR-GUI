from collections.abc import Sequence

import numpy as np
from geometry import Box2DFormat, Boxes2D
from open_vocabulary_segmentation import (
    BoxExemplars,
    DetectorSettings,
    ImageExemplars,
    OpenVocabularySegmenter,
    Prompt,
    PromptableSegmenter,
    SegmentationResult,
    SegmenterLoader,
)
from open_vocabulary_segmentation.backends.box_prompted import BoxPromptedSegmenter

from ....data_types import FloatArray, ImageSize
from ....media import KeyedPicture
from ....prompting import ExemplarBox, FramePrompt, LabeledPrompt, PromptClass
from ....results import FrameResult
from ...recognition_parts.detector_prompt_builder import DetectorPromptBuilder
from ...recognition_parts.marked_object_recognizer import MarkedObjectRecognizer
from ...recognition_parts.mask_instance_collector import MaskInstanceCollector
from ..promptable_segmentation.recognition_model import PromptableSegmentationModel
from ..promptable_segmentation.recognizer import PromptableSegmentationRecognizer
from ..recognizer import Recognizer
from .recognition_model import SegmentationModel


class SegmentationRecognizer(Recognizer[SegmentationModel]):
    """
    Loaded ``open_vocabulary_segmentation`` segmenter; masks are kept compact as ``InstanceMask``s.

    For SAM 3, the exemplar boxes drawn on each picture join the phrases of their class there. A class queried by
    exemplar boxes alone is segmented only on the pictures holding a positive box of it, so the pictures of a
    mini-batch are segmented in groups sharing the same classes.

    A model taking object marks also segments the objects marked on each picture with its promptable segmenter and
    reports them with the instances of the class queries. SAM, SAM 2 and EdgeTAM reuse the segmenter masking the boxes
    of their detector; the others load their promptable segmenter the first time a picture holds a mark.
    """

    def __init__(self, model: SegmentationModel) -> None:
        """
        Load the segmenter and, for SAM and SAM 2, its box detector.

        Parameters
        ----------
        model : SegmentationModel
            Settings to load.
        """
        super().__init__(model, SegmentationModel)
        self._segmenter: OpenVocabularySegmenter = SegmenterLoader.load(model.settings)
        self._prompts: DetectorPromptBuilder = DetectorPromptBuilder()
        self._marked_object_recognizer: MarkedObjectRecognizer[PromptableSegmentationModel] = MarkedObjectRecognizer(
            model.mark_model, self._load_mark_recognizer
        )

    def _apply_model(self) -> None:
        self._segmenter.settings = self._model.settings
        box_detector_settings: DetectorSettings | None = self._model.settings.box_detector
        if isinstance(self._segmenter, BoxPromptedSegmenter) and box_detector_settings is not None:
            self._segmenter.box_detector.settings = box_detector_settings
            self._segmenter.mask_segmenter.settings = self._model.settings.promptable_settings()
        self._marked_object_recognizer.adopt(self._model.mark_model)

    def recognize(self, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        """Segment the instances of the prompt and the marked objects on some pictures."""
        groups: dict[tuple[str, ...], list[int]] = {}
        for index, picture in enumerate(pictures):
            groups.setdefault(self._class_names_on(picture, prompt), []).append(index)
        results: dict[int, FrameResult] = {}
        for class_names, indices in groups.items():
            group: list[KeyedPicture] = [pictures[index] for index in indices]
            results.update(zip(indices, self._segment_group(group, prompt.restricted_to(class_names)), strict=True))
        return [
            self._marked_object_recognizer.added_to(results[index], picture, prompt)
            if prompt.frame_prompt_of(picture.frame_key).marks
            else results[index]
            for index, picture in enumerate(pictures)
        ]

    def _load_mark_recognizer(self, model: PromptableSegmentationModel) -> PromptableSegmentationRecognizer:
        loaded: PromptableSegmenter | None = (
            self._segmenter.mask_segmenter if isinstance(self._segmenter, BoxPromptedSegmenter) else None
        )
        return PromptableSegmentationRecognizer(model, loaded)

    def _class_names_on(self, picture: KeyedPicture, prompt: LabeledPrompt) -> tuple[str, ...]:
        frame_prompt: FramePrompt = prompt.frame_prompt_of(picture.frame_key)
        return tuple(
            prompt_class.name
            for prompt_class in prompt.classes
            if not prompt_class.is_exemplar_only
            or (self._segmenter.is_exemplar_supported and frame_prompt.has_positive_exemplar(prompt_class.name))
        )

    def _segment_group(self, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt) -> list[FrameResult]:
        if not prompt.classes:
            return [MaskInstanceCollector(ImageSize.from_image(picture.image)).result() for picture in pictures]
        library_prompt: Prompt = self._prompts.build(prompt)
        exemplars: list[ImageExemplars | None] | None = (
            [self._exemplars_of(prompt, prompt.frame_prompt_of(picture.frame_key)) for picture in pictures]
            if self._segmenter.is_exemplar_supported and prompt.is_exemplar_queried
            else None
        )
        results: list[SegmentationResult] = self._segmenter.segment_images(
            [picture.image for picture in pictures], library_prompt, exemplars
        )
        return [self._convert(result, prompt.prompt_labels) for result in results]

    @classmethod
    def _exemplars_of(cls, prompt: LabeledPrompt, frame_prompt: FramePrompt) -> ImageExemplars | None:
        exemplars_by_class: dict[str, BoxExemplars] = {}
        for prompt_class in prompt.classes:
            class_exemplars: BoxExemplars | None = cls._class_exemplars(prompt_class, frame_prompt)
            if class_exemplars is not None:
                exemplars_by_class[prompt_class.name] = class_exemplars
        return ImageExemplars(exemplars_by_class) if exemplars_by_class else None

    @classmethod
    def _class_exemplars(cls, prompt_class: PromptClass, frame_prompt: FramePrompt) -> BoxExemplars | None:
        boxes: tuple[ExemplarBox, ...] = frame_prompt.exemplars_of(prompt_class.name)
        positive_boxes: Boxes2D[FloatArray] | None = cls._boxes_of([box for box in boxes if box.is_positive])
        negative_boxes: Boxes2D[FloatArray] | None = cls._boxes_of([box for box in boxes if not box.is_positive])
        if positive_boxes is None and negative_boxes is None:
            return None
        if prompt_class.is_exemplar_only and positive_boxes is None:
            return None
        return BoxExemplars(
            positive_boxes=positive_boxes,
            negative_boxes=negative_boxes,
            is_text_ignored=prompt_class.is_exemplar_only,
        )

    @staticmethod
    def _boxes_of(boxes: Sequence[ExemplarBox]) -> Boxes2D[FloatArray] | None:
        if not boxes:
            return None
        return Boxes2D.register(
            value=np.array([box.xyxy for box in boxes], dtype=np.float64).reshape(-1, 4), box2d_format=Box2DFormat.XYXY
        )

    @staticmethod
    def _convert(result: SegmentationResult, prompt_labels: tuple[str, ...]) -> FrameResult:
        collector: MaskInstanceCollector = MaskInstanceCollector(result.image_size)
        class_ids: list[int] = [int(class_id) for class_id in result.class_ids]
        query_ids: list[int] = [int(query_id) for query_id in result.query_ids]
        for mask, class_id, query_id, confidence in zip(
            result.masks,
            class_ids,
            query_ids,
            result.confidences.tolist(),
            strict=True,
        ):
            collector.add(mask, result.class_names[class_id], prompt_labels[query_id], confidence)
        return collector.result()
