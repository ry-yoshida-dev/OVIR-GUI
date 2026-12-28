from collections.abc import Mapping
from typing import ClassVar

from ...results import RecognitionTask
from ..models.classification.recognition_model import ClassificationModel
from ..models.concept_tracking.recognition_model import ConceptTrackingModel
from ..models.detection.recognition_model import DetectionModel
from ..models.mask_generation.recognition_model import MaskGenerationModel
from ..models.object_tracking.recognition_model import ObjectTrackingModel
from ..models.promptable_segmentation.recognition_model import PromptableSegmentationModel
from ..models.recognition_model import RecognitionModel
from ..models.segmentation.recognition_model import SegmentationModel
from ..presets.backend_traits import BackendTraits
from ..presets.model import ModelPreset
from ..presets.segmentation_mode import SegmentationMode


class ModelRegistry:
    """
    Model class of every task and segmentation mode, the one place a new kind of model is added.

    A backend of the classification or detection task is read by the model class of its task, and a backend of the
    segmentation task by the model class of its ``SegmentationMode``.
    """

    MODEL_CLASSES: ClassVar[Mapping[tuple[RecognitionTask, SegmentationMode | None], type[RecognitionModel]]] = {
        (RecognitionTask.CLASSIFICATION, None): ClassificationModel,
        (RecognitionTask.DETECTION, None): DetectionModel,
        (RecognitionTask.SEGMENTATION, SegmentationMode.CONCEPT): SegmentationModel,
        (RecognitionTask.SEGMENTATION, SegmentationMode.PROMPTABLE): PromptableSegmentationModel,
        (RecognitionTask.SEGMENTATION, SegmentationMode.MASK_GENERATION): MaskGenerationModel,
        (RecognitionTask.SEGMENTATION, SegmentationMode.OBJECT_TRACKING): ObjectTrackingModel,
        (RecognitionTask.SEGMENTATION, SegmentationMode.CONCEPT_TRACKING): ConceptTrackingModel,
    }

    @classmethod
    def model_class_of(cls, task: RecognitionTask, backend: str) -> type[RecognitionModel]:
        """
        Model class reading the presets of a backend.

        Parameters
        ----------
        task : RecognitionTask
            Task of the backend.
        backend : str
            Backend of a preset.

        Returns
        -------
        type[RecognitionModel]
            Class of the task, or of the segmentation mode the backend is written with.

        Raises
        ------
        ValueError
            If the folder prefix of a segmentation backend names no mode.
        """
        mode: SegmentationMode | None = (
            SegmentationMode.of_backend(backend) if task is RecognitionTask.SEGMENTATION else None
        )
        return cls.MODEL_CLASSES[(task, mode)]

    @classmethod
    def read_preset(cls, preset: ModelPreset) -> RecognitionModel:
        """
        Model of a preset as written in its file, read by the model class of its task and segmentation mode.

        Parameters
        ----------
        preset : ModelPreset
            Preset to read.

        Returns
        -------
        RecognitionModel
            Model of the preset.

        Raises
        ------
        KeyError
            If the preset lacks its section.
        TypeError
            If the section, or a mapping within it, is not a mapping.
        ValueError
            If the section does not describe valid settings of the preset's backend.
        """
        return cls.model_class_of(preset.task, preset.backend).from_preset(preset)

    @classmethod
    def traits_of(cls, task: RecognitionTask, backend: str) -> BackendTraits:
        """
        Options a backend offers, read from its name without loading a preset.

        Parameters
        ----------
        task : RecognitionTask
            Task of the backend.
        backend : str
            Model family.

        Returns
        -------
        BackendTraits
            Image poolings of a classifier, and whether a segmenter masks detector boxes.

        Raises
        ------
        ValueError
            If the backend is not a family of the task.
        """
        return cls.model_class_of(task, backend).traits_of(backend)
