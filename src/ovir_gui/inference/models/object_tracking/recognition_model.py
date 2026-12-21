from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, Self

from dataclass_initializer import DataclassInitializer
from omegaconf import DictConfig
from open_vocabulary_segmentation import Device, ObjectTrackerSettings, Precision, PromptElement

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
from .model_overrides import ObjectTrackingOverrides

if TYPE_CHECKING:
    from ..detection.recognition_model import DetectionModel
    from ..recognizer import Recognizer


class ObjectTrackingModel(RecognitionModel):
    """
    Video object tracker of ``open_vocabulary_segmentation`` (SAM 2, SAM 3 tracker, EdgeTAM).

    Objects marked on some frames of a video are segmented on every following frame, read in order with a memory of
    the past; a mark on a later frame corrects its object from there on. An image is a video of one frame. Objects
    whose presence score is below the minimum are left out of a frame; the minimum is read at inference time.

    Attributes
    ----------
    minimum_presence : float
        Lowest presence score of an object shown on a frame, in ``[0, 1]``.
    """

    TASK: ClassVar[RecognitionTask] = RecognitionTask.SEGMENTATION
    OVERRIDES: ClassVar[type[ModelOverrides]] = ObjectTrackingOverrides
    MODE: ClassVar[SegmentationMode] = SegmentationMode.OBJECT_TRACKING
    SECTION_KEY: ClassVar[str] = SegmentationMode.OBJECT_TRACKING.section_key
    DEFAULT_MINIMUM_PRESENCE: ClassVar[float] = 0.5
    SUPPORTED_ELEMENTS: ClassVar[frozenset[PromptElement]] = frozenset({PromptElement.POINT, PromptElement.BOX})

    def __init__(self, preset: ModelPreset, settings: ObjectTrackerSettings, minimum_presence: float) -> None:
        """
        Keep the preset and its settings.

        Parameters
        ----------
        preset : ModelPreset
            Preset the settings were read from.
        settings : ObjectTrackerSettings
            Library settings, possibly overridden.
        minimum_presence : float
            Lowest presence score of a shown object.

        Raises
        ------
        ValueError
            If the minimum presence is outside ``[0, 1]``.
        """
        if not 0.0 <= minimum_presence <= 1.0:
            raise ValueError(f"minimum_presence must be in [0, 1]. got {minimum_presence}")
        super().__init__(preset)
        self._settings: ObjectTrackerSettings = settings
        self.minimum_presence: float = minimum_presence

    @classmethod
    def _of_section(cls, preset: ModelPreset, section: DictConfig) -> Self:
        """Build the object tracker settings of the ``object_tracker`` section, with the default minimum presence."""
        return cls(preset, DataclassInitializer.build(ObjectTrackerSettings, section), cls.DEFAULT_MINIMUM_PRESENCE)

    @property
    def _declared_backend(self) -> str:
        return f"{self.MODE.backend_prefix}{self._settings.backend.value}"

    @property
    def settings(self) -> ObjectTrackerSettings:
        """
        Library settings.

        Returns
        -------
        ObjectTrackerSettings
            Settings with overrides applied.
        """
        return self._settings

    @property
    def _engine_settings(self) -> EngineSettings:
        return self._settings

    @property
    def supported_query_kinds(self) -> frozenset[QueryKind]:
        """Object marks."""
        return frozenset({QueryKind.MARK})

    @property
    def prompt_mode(self) -> PromptMode:
        """Objects marked on the pictures."""
        return PromptMode.MARKS

    @property
    def is_sequential(self) -> bool:
        """Always true: the frames of a video are followed in order."""
        return True

    @property
    def options(self) -> tuple[ProfileOption, ...]:
        """Minimum presence of a shown object."""
        return (ProfileOption("Min presence", self.format_threshold(self.minimum_presence)),)

    @property
    def overrides(self) -> ObjectTrackingOverrides:
        """Minimum presence of a shown object."""
        return ObjectTrackingOverrides(minimum_presence=self.minimum_presence)

    @property
    def usage_description(self) -> str:
        """How objects are marked and followed."""
        return "Mark objects on any frame, then inferring every sampled frame follows them through the video."

    @property
    def threshold_controls(self) -> ThresholdControls:
        """Minimum presence read while tracking."""
        return ThresholdControls(confidence_label="Min presence", is_nms_shown=False, is_minimum_confidence_shown=False)

    def customized(
        self, setup: ModelSetup, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "ObjectTrackingModel":
        """
        Apply the device, precision and overrides of a setup to the preset.

        Parameters
        ----------
        setup : ModelSetup
            Device, precision, and ``ObjectTrackingOverrides`` of the minimum presence to use.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        ObjectTrackingModel
            Model with the overrides applied.

        Raises
        ------
        TypeError
            If the overrides belong to another kind of model.
        """
        overrides: ObjectTrackingOverrides = self.own_overrides(setup.overrides, ObjectTrackingOverrides)
        settings: ObjectTrackerSettings = replace(
            self._settings, device=Device(setup.device.value), precision=Precision(setup.precision.value)
        )
        minimum_presence: float = (
            self.minimum_presence if overrides.minimum_presence is None else overrides.minimum_presence
        )
        return ObjectTrackingModel(self.preset, settings, minimum_presence)

    def build_recognizer(self) -> "Recognizer[ObjectTrackingModel]":
        """Load the object tracker."""
        from .recognizer import ObjectTrackingRecognizer

        return ObjectTrackingRecognizer(self)
