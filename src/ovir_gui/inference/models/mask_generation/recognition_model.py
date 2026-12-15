from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar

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
from ...presets.model import ModelPreset
from ...presets.segmentation_mode import SegmentationMode
from ...presets.selection import ModelSelection
from ...profiles.option import ProfileOption
from ..engine_settings import EngineSettings
from ..recognition_model import RecognitionModel
from ..threshold_controls import ThresholdControls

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
    MODE: ClassVar[SegmentationMode] = SegmentationMode.GENERATION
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
    def from_preset(cls, preset: ModelPreset) -> "MaskGenerationModel":
        """
        Read a mask generation preset.

        Parameters
        ----------
        preset : ModelPreset
            YAML preset with a ``mask_generator`` section.

        Returns
        -------
        MaskGenerationModel
            Model of the preset.

        Raises
        ------
        KeyError
            If the section is missing.
        ValueError
            If the section does not describe valid settings of the preset's backend.
        """
        section: DictConfig = preset.read_section(cls.MODE.section_key)
        settings: MaskGeneratorSettings = DataclassInitializer.build(MaskGeneratorSettings, section)
        preset.require_backend(f"{cls.MODE.backend_prefix}{settings.segmenter.backend.value}")
        return cls(preset, settings)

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

    def as_selection(self) -> ModelSelection:
        """Add the minimum predicted IoU and the NMS threshold."""
        return replace(
            super().as_selection(),
            confidence_threshold=self._settings.options.predicted_iou_threshold,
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

    def fitted(self, selection: ModelSelection) -> ModelSelection:
        """Clear the box detector and the batch size."""
        return replace(selection, box_detector_label=None, batch_size=None)

    def customized(
        self, selection: ModelSelection, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "MaskGenerationModel":
        """
        Apply the overrides of a selection to the preset.

        Parameters
        ----------
        selection : ModelSelection
            Device, precision, minimum predicted IoU and box NMS threshold to use; NMS off keeps overlapping masks.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        MaskGenerationModel
            Model with the overrides applied.
        """
        options: MaskGenerationOptions = replace(
            self._settings.options,
            predicted_iou_threshold=(
                self._settings.options.predicted_iou_threshold
                if selection.confidence_threshold is None
                else selection.confidence_threshold
            ),
            box_nms_threshold=(
                self.DISABLED_NMS_THRESHOLD if selection.nms_iou_threshold is None else selection.nms_iou_threshold
            ),
        )
        segmenter: PromptableSegmenterSettings = replace(
            self._settings.segmenter,
            device=Device(selection.device.value),
            precision=Precision(selection.precision.value),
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
