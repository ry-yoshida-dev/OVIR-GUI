from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, Self

from dataclass_initializer import DataclassInitializer
from omegaconf import DictConfig
from open_vocabulary_segmentation import Device, Precision, PromptableSegmenterSettings, PromptElement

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
from .model_overrides import PromptableSegmentationOverrides

if TYPE_CHECKING:
    from ..detection.recognition_model import DetectionModel
    from ..recognizer import Recognizer


class PromptableSegmentationModel(RecognitionModel):
    """
    Promptable segmenter of ``open_vocabulary_segmentation`` (SAM, SAM 2, SAM 3 tracker, EdgeTAM, Florence-2).

    Each object marked on a picture by points and a box is segmented on that picture and reported under the class of
    its mark with its predicted IoU as confidence. Every mask is kept, so the minimum is tuned afterwards through the
    class minimums without recognizing again.
    """

    TASK: ClassVar[RecognitionTask] = RecognitionTask.SEGMENTATION
    OVERRIDES: ClassVar[type[ModelOverrides]] = PromptableSegmentationOverrides
    MODE: ClassVar[SegmentationMode] = SegmentationMode.PROMPTABLE
    SECTION_KEY: ClassVar[str] = SegmentationMode.PROMPTABLE.section_key

    def __init__(self, preset: ModelPreset, settings: PromptableSegmenterSettings) -> None:
        """
        Keep the preset and its settings.

        Parameters
        ----------
        preset : ModelPreset
            Preset the settings were read from.
        settings : PromptableSegmenterSettings
            Library settings, possibly overridden.
        """
        super().__init__(preset)
        self._settings: PromptableSegmenterSettings = settings

    @classmethod
    def _of_section(cls, preset: ModelPreset, section: DictConfig) -> Self:
        """Build the promptable segmenter settings of the ``promptable_segmenter`` section."""
        return cls(preset, DataclassInitializer.build(PromptableSegmenterSettings, section))

    @property
    def _declared_backend(self) -> str:
        return f"{self.MODE.backend_prefix}{self._settings.backend.value}"

    @property
    def settings(self) -> PromptableSegmenterSettings:
        """
        Library settings.

        Returns
        -------
        PromptableSegmenterSettings
            Settings with overrides applied.
        """
        return self._settings

    @property
    def supported_elements(self) -> frozenset[PromptElement]:
        """
        Parts of a mark the model reads.

        Returns
        -------
        frozenset[PromptElement]
            Points, boxes and masks for the SAM families, boxes for Florence-2.
        """
        return self._settings.backend.supported_prompt_elements

    @property
    def is_point_supported(self) -> bool:
        """
        Whether clicked points reach the model, rather than boxes only.

        Returns
        -------
        bool
            False for Florence-2.
        """
        return PromptElement.POINT in self.supported_elements

    @property
    def _engine_settings(self) -> EngineSettings:
        return self._settings

    @property
    def batch_size(self) -> int:
        """Images per forward pass of the settings."""
        return self._settings.batch_size

    @property
    def supported_query_kinds(self) -> frozenset[QueryKind]:
        """Object marks."""
        return frozenset({QueryKind.MARK})

    @property
    def prompt_mode(self) -> PromptMode:
        """Objects marked on the pictures."""
        return PromptMode.MARKS

    @property
    def options(self) -> tuple[ProfileOption, ...]:
        """None, as every mask is kept and filtered by the review."""
        return ()

    @property
    def overrides(self) -> PromptableSegmentationOverrides:
        """Batch size of the settings."""
        return PromptableSegmentationOverrides(batch_size=self._settings.batch_size)

    @property
    def usage_description(self) -> str:
        """How objects are marked, by points or by boxes only."""
        if self.is_point_supported:
            return "Click on an object (Exclude removes a spot) or drag a box around it."
        return "Drag a box around each object; this model takes boxes only."

    @property
    def threshold_controls(self) -> ThresholdControls:
        """Minimum confidence applied by the review."""
        return ThresholdControls(confidence_label=None, is_nms_shown=False, is_minimum_confidence_shown=True)

    def customized(
        self, setup: ModelSetup, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "PromptableSegmentationModel":
        """
        Apply the device, precision and overrides of a setup to the preset.

        Parameters
        ----------
        setup : ModelSetup
            Device, precision, and ``PromptableSegmentationOverrides`` of the batch size to use.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        PromptableSegmentationModel
            Model with the overrides applied.

        Raises
        ------
        TypeError
            If the overrides belong to another kind of model.
        """
        overrides: PromptableSegmentationOverrides = self.own_overrides(
            setup.overrides, PromptableSegmentationOverrides
        )
        settings: PromptableSegmenterSettings = replace(
            self._settings,
            device=Device(setup.device.value),
            precision=Precision(setup.precision.value),
            batch_size=self._settings.batch_size if overrides.batch_size is None else overrides.batch_size,
        )
        return PromptableSegmentationModel(self.preset, settings)

    def build_recognizer(self) -> "Recognizer[PromptableSegmentationModel]":
        """Load the promptable segmenter."""
        from .recognizer import PromptableSegmentationRecognizer

        return PromptableSegmentationRecognizer(self)
