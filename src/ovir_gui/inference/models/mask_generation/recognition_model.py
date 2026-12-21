from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, Self

from dataclass_initializer import DataclassInitializer
from omegaconf import DictConfig
from open_vocabulary_segmentation import (
    Device,
    MaskGenerationOptions,
    MaskGeneratorSettings,
    Precision,
    PromptableSegmenterSettings,
)

from ....prompting import PromptMode, QueryKind
from ....results import RecognitionTask
from ...model_settings.engine import EngineSettings
from ...model_settings.setup import ModelSetup
from ...model_settings.threshold_controls import ThresholdControls
from ...presets.model import ModelPreset
from ...presets.segmentation_mode import SegmentationMode
from ...profiles.option import ProfileOption
from ..model_overrides import ModelOverrides
from ..recognition_model import RecognitionModel
from .model_overrides import MaskGenerationOverrides

if TYPE_CHECKING:
    from ..detection.recognition_model import DetectionModel
    from ..recognizer import Recognizer


class MaskGenerationModel(RecognitionModel):
    """
    Automatic mask generator of ``open_vocabulary_segmentation``, segmenting every region of a picture.

    A grid of point prompts covers the picture; masks are kept by predicted IoU and deduplicated by box NMS. Every
    region is reported under ``REGION_CLASS_NAME``. Both thresholds are read at inference time. The library segments one
    picture at a time, so there is no batch size to choose.
    """

    TASK: ClassVar[RecognitionTask] = RecognitionTask.SEGMENTATION
    OVERRIDES: ClassVar[type[ModelOverrides]] = MaskGenerationOverrides
    MODE: ClassVar[SegmentationMode] = SegmentationMode.GENERATION
    SECTION_KEY: ClassVar[str] = SegmentationMode.GENERATION.section_key
    REGION_CLASS_NAME: ClassVar[str] = "region"
    PROMPT_LABEL: ClassVar[str] = "automatic"
    DISABLED_NMS_THRESHOLD: ClassVar[float] = 1.0

    def __init__(self, preset: ModelPreset, settings: MaskGeneratorSettings) -> None:
        """
        Keep the preset and its settings.

        Parameters
        ----------
        preset : ModelPreset
            Preset the settings were read from.
        settings : MaskGeneratorSettings
            Library settings, possibly overridden.
        """
        super().__init__(preset)
        self._settings: MaskGeneratorSettings = settings

    @classmethod
    def _of_section(cls, preset: ModelPreset, section: DictConfig) -> Self:
        """Build the mask generator settings of the ``mask_generator`` section."""
        return cls(preset, DataclassInitializer.build(MaskGeneratorSettings, section))

    @property
    def _declared_backend(self) -> str:
        return f"{self.MODE.backend_prefix}{self._settings.segmenter.backend.value}"

    @property
    def settings(self) -> MaskGeneratorSettings:
        """
        Library settings.

        Returns
        -------
        MaskGeneratorSettings
            Settings with overrides applied.
        """
        return self._settings

    @property
    def _engine_settings(self) -> EngineSettings:
        return self._settings.segmenter

    @property
    def supported_query_kinds(self) -> frozenset[QueryKind]:
        """None, as every region is segmented without a prompt."""
        return frozenset()

    @property
    def prompt_mode(self) -> PromptMode:
        """Automatic, without classes or marks."""
        return PromptMode.AUTOMATIC

    @property
    def options(self) -> tuple[ProfileOption, ...]:
        """Minimum predicted IoU, NMS threshold and density of the point grid."""
        options: MaskGenerationOptions = self._settings.options
        return (
            ProfileOption("Min IoU", self.format_threshold(options.predicted_iou_threshold)),
            ProfileOption("NMS", self.format_threshold(self._nms_threshold)),
            ProfileOption("Points", f"{options.points_per_side}²"),
        )

    @property
    def overrides(self) -> MaskGenerationOverrides:
        """Minimum predicted IoU and NMS threshold of the settings."""
        return MaskGenerationOverrides(
            predicted_iou_threshold=self._settings.options.predicted_iou_threshold,
            nms_iou_threshold=self._nms_threshold,
        )

    @property
    def usage_description(self) -> str:
        """What is segmented without classes."""
        return "Segments every region of the picture; no classes are needed."

    @property
    def threshold_controls(self) -> ThresholdControls:
        """Minimum predicted IoU and NMS read while generating."""
        return ThresholdControls(confidence_label="Min IoU", is_nms_shown=True, is_minimum_confidence_shown=False)

    def customized(
        self, setup: ModelSetup, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "MaskGenerationModel":
        """
        Apply the device, precision and overrides of a setup to the preset.

        Parameters
        ----------
        setup : ModelSetup
            Device, precision, and ``MaskGenerationOverrides`` of minimum predicted IoU and box NMS threshold to use;
            NMS off keeps overlapping masks.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        MaskGenerationModel
            Model with the overrides applied.

        Raises
        ------
        TypeError
            If the overrides belong to another kind of model.
        """
        overrides: MaskGenerationOverrides = self.own_overrides(setup.overrides, MaskGenerationOverrides)
        options: MaskGenerationOptions = replace(
            self._settings.options,
            predicted_iou_threshold=(
                self._settings.options.predicted_iou_threshold
                if overrides.predicted_iou_threshold is None
                else overrides.predicted_iou_threshold
            ),
            box_nms_threshold=(
                self.DISABLED_NMS_THRESHOLD if overrides.nms_iou_threshold is None else overrides.nms_iou_threshold
            ),
        )
        segmenter: PromptableSegmenterSettings = replace(
            self._settings.segmenter,
            device=Device(setup.device.value),
            precision=Precision(setup.precision.value),
        )
        return MaskGenerationModel(self.preset, replace(self._settings, segmenter=segmenter, options=options))

    def build_recognizer(self) -> "Recognizer[MaskGenerationModel]":
        """Load the mask generator."""
        from .recognizer import MaskGenerationRecognizer

        return MaskGenerationRecognizer(self)

    @property
    def _nms_threshold(self) -> float | None:
        threshold: float = self._settings.options.box_nms_threshold
        return None if threshold >= self.DISABLED_NMS_THRESHOLD else threshold
