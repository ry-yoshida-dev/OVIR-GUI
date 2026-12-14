from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar

from dataclass_initializer import DataclassInitializer
from omegaconf import DictConfig
from open_vocabulary_segmentation import ConceptTrackerSettings, Device, Precision

from ....prompting import QueryKind
from ....results import RecognitionTask
from ...compute.device import ComputeDevice
from ...compute.precision import ComputePrecision
from ...presets.model import ModelPreset
from ...presets.segmentation_mode import SegmentationMode
from ...presets.selection import ModelSelection
from ...profiles.option import ProfileOption
from ..object_tracking.recognition_model import ObjectTrackingModel
from ..recognition_model import RecognitionModel
from ..threshold_controls import ThresholdControls

if TYPE_CHECKING:
    from ..detection.recognition_model import DetectionModel
    from ..recognizer import Recognizer


class ConceptTrackingModel(RecognitionModel):
    """
    SAM 3 video concept tracker of ``open_vocabulary_segmentation``.

    Every instance of the phrases and reference images of the classes is detected on each frame of a video, read in
    order, and matched with the tracks of earlier frames; results name the track of each instance. An image is a video
    of one frame. With the object tracker of the same weights, the objects marked on some frames are followed as well,
    so one model reads both class queries and object marks.
    """

    TASK: ClassVar[RecognitionTask] = RecognitionTask.SEGMENTATION
    MODE: ClassVar[SegmentationMode] = SegmentationMode.CONCEPT_TRACKING
    FAMILY_NAME: ClassVar[str] = "sam3"

    def __init__(
        self, preset: ModelPreset, settings: ConceptTrackerSettings, mark_model: ObjectTrackingModel | None = None
    ) -> None:
        """
        Parameters
        ----------
        preset : ModelPreset
            Preset the settings were read from.
        settings : ConceptTrackerSettings
            Library settings, possibly overridden.
        mark_model : ObjectTrackingModel | None
            Object tracker following the objects marked on the frames; ``None`` when the model takes no object marks.
        """
        super().__init__(preset)
        self._settings: ConceptTrackerSettings = settings
        self._mark_model: ObjectTrackingModel | None = mark_model

    @classmethod
    def from_preset(cls, preset: ModelPreset) -> "ConceptTrackingModel":
        """
        Read a concept tracking preset.

        Parameters
        ----------
        preset : ModelPreset
            YAML preset with a ``concept_tracker`` section.

        Returns
        -------
        ConceptTrackingModel
            Model of the preset.

        Raises
        ------
        KeyError
            If the section is missing.
        ValueError
            If the section does not describe valid settings, or the preset is not of SAM 3.
        """
        section: DictConfig = preset.read_section(cls.MODE.section_key)
        settings: ConceptTrackerSettings = DataclassInitializer.build(ConceptTrackerSettings, section)
        if f"{cls.MODE.backend_prefix}{cls.FAMILY_NAME}" != preset.backend:
            raise ValueError(f"{preset.label}: concept tracking runs SAM 3 only")
        return cls(preset, settings)

    def with_mark_model(self, mark_model: ObjectTrackingModel) -> "ConceptTrackingModel":
        """
        Same model also following the objects marked on the frames.

        Parameters
        ----------
        mark_model : ObjectTrackingModel
            Object tracker of the same family.

        Returns
        -------
        ConceptTrackingModel
            Copy taking object marks besides its class queries.
        """
        return ConceptTrackingModel(self.preset, self._settings, mark_model)

    @property
    def mark_model(self) -> ObjectTrackingModel | None:
        """
        Object tracker following the objects marked on the frames.

        Returns
        -------
        ObjectTrackingModel | None
            ``None`` when the model takes no object marks.
        """
        return self._mark_model

    @property
    def settings(self) -> ConceptTrackerSettings:
        """
        Library settings.

        Returns
        -------
        ConceptTrackerSettings
            Settings with overrides applied.
        """
        return self._settings

    @property
    def weights_path(self) -> str:
        return self._settings.weights_path

    @property
    def device(self) -> ComputeDevice:
        return ComputeDevice(self._settings.device.value)

    @property
    def precision(self) -> ComputePrecision:
        return ComputePrecision(self._settings.precision.value)

    @property
    def supported_precisions(self) -> tuple[ComputePrecision, ...]:
        return tuple(ComputePrecision(precision.value) for precision in Precision)

    @property
    def batch_size(self) -> int:
        return 1

    @property
    def supported_query_kinds(self) -> frozenset[QueryKind]:
        mark_kinds: frozenset[QueryKind] = frozenset() if self._mark_model is None else frozenset({QueryKind.MARK})
        return frozenset({QueryKind.TEXT, QueryKind.VISUAL}) | mark_kinds

    @property
    def is_sequential(self) -> bool:
        return True

    @property
    def options(self) -> tuple[ProfileOption, ...]:
        return (
            ProfileOption("Conf", self.format_threshold(self._settings.confidence_threshold)),
            ProfileOption("Track score", self.format_threshold(self._settings.tracker_score_threshold)),
        )

    def loading_signature(self) -> tuple[str, ...]:
        return (
            self.TASK.value,
            self.MODE.value,
            self._settings.weights_path,
            self._settings.device.value,
            self._settings.precision.value,
        )

    def as_selection(self) -> ModelSelection:
        return ModelSelection(
            task=self.TASK,
            backend=self.backend,
            preset_name=self.preset.name,
            device=self.device,
            precision=self.precision,
            confidence_threshold=self._settings.confidence_threshold,
        )

    @property
    def usage_description(self) -> str:
        description: str = "Detects every instance of the prompts and follows it through the video."
        if self._mark_model is None:
            return description
        return f"{description} Objects marked on any frame are followed too."

    @property
    def threshold_controls(self) -> ThresholdControls:
        return ThresholdControls(confidence_label="Conf.", is_nms_shown=False, is_minimum_confidence_shown=False)

    def fitted(self, selection: ModelSelection) -> ModelSelection:
        return replace(selection, nms_iou_threshold=None, box_detector_label=None, batch_size=None)

    def customized(
        self, selection: ModelSelection, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "ConceptTrackingModel":
        """
        Same preset with the overrides of a selection.

        Parameters
        ----------
        selection : ModelSelection
            Device, precision and detection confidence threshold to use.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        ConceptTrackingModel
            Model with the overrides applied.
        """
        settings: ConceptTrackerSettings = replace(
            self._settings,
            device=Device(selection.device.value),
            precision=Precision(selection.precision.value),
            confidence_threshold=(
                self._settings.confidence_threshold
                if selection.confidence_threshold is None
                else selection.confidence_threshold
            ),
        )
        mark_model: ObjectTrackingModel | None = (
            None
            if self._mark_model is None
            else self._mark_model.customized(replace(selection, confidence_threshold=None), box_detector_of)
        )
        return ConceptTrackingModel(self.preset, settings, mark_model)

    def build_recognizer(self) -> "Recognizer[ConceptTrackingModel]":
        from .recognizer import ConceptTrackingRecognizer

        return ConceptTrackingRecognizer(self)
