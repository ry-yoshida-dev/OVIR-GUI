from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar

from dataclass_initializer import DataclassInitializer
from omegaconf import DictConfig
from open_vocabulary_segmentation import Device, ObjectTrackerSettings, Precision, PromptElement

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
    MODE: ClassVar[SegmentationMode] = SegmentationMode.OBJECT_TRACKING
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
    def from_preset(cls, preset: ModelPreset) -> "ObjectTrackingModel":
        """
        Read an object tracking preset.

        Parameters
        ----------
        preset : ModelPreset
            YAML preset with an ``object_tracker`` section.

        Returns
        -------
        ObjectTrackingModel
            Model of the preset.

        Raises
        ------
        KeyError
            If the section is missing.
        ValueError
            If the section does not describe valid settings of the preset's backend.
        """
        section: DictConfig = preset.read_section(cls.MODE.section_key)
        settings: ObjectTrackerSettings = DataclassInitializer.build(ObjectTrackerSettings, section)
        preset.require_backend(f"{cls.MODE.backend_prefix}{settings.backend.value}")
        return cls(preset, settings, cls.DEFAULT_MINIMUM_PRESENCE)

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

    def as_selection(self) -> ModelSelection:
        """Add the minimum presence as the confidence threshold."""
        return replace(
            super().as_selection(),
            confidence_threshold=self.minimum_presence,
        )

    @property
    def usage_description(self) -> str:
        """How objects are marked and followed."""
        return "Mark objects on any frame, then inferring every sampled frame follows them through the video."

    @property
    def threshold_controls(self) -> ThresholdControls:
        """Minimum presence read while tracking."""
        return ThresholdControls(confidence_label="Min presence", is_nms_shown=False, is_minimum_confidence_shown=False)

    def fitted(self, selection: ModelSelection) -> ModelSelection:
        """Clear the NMS threshold, the box detector and the batch size."""
        return replace(selection, nms_iou_threshold=None, box_detector_label=None, batch_size=None)

    def customized(
        self, selection: ModelSelection, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "ObjectTrackingModel":
        """
        Apply the overrides of a selection to the preset.

        Parameters
        ----------
        selection : ModelSelection
            Device, precision and minimum presence to use.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        ObjectTrackingModel
            Model with the overrides applied.
        """
        settings: ObjectTrackerSettings = replace(
            self._settings, device=Device(selection.device.value), precision=Precision(selection.precision.value)
        )
        minimum_presence: float = (
            self.minimum_presence if selection.confidence_threshold is None else selection.confidence_threshold
        )
        return ObjectTrackingModel(self.preset, settings, minimum_presence)

    def build_recognizer(self) -> "Recognizer[ObjectTrackingModel]":
        """Load the object tracker."""
        from .recognizer import ObjectTrackingRecognizer

        return ObjectTrackingRecognizer(self)
