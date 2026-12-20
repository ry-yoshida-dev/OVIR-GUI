from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, Self

from dataclass_initializer import DataclassInitializer
from omegaconf import DictConfig
from open_vocabulary_segmentation import ConceptTrackerSettings, Device, Precision

from ....prompting import QueryKind
from ....results import RecognitionTask
from ...presets.model import ModelPreset
from ...presets.segmentation_mode import SegmentationMode
from ...presets.segmentation_usage import SegmentationUsage
from ...profiles.option import ProfileOption
from ..engine_settings import EngineSettings
from ..model_overrides import ModelOverrides
from ..object_tracking.model_overrides import ObjectTrackingOverrides
from ..object_tracking.recognition_model import ObjectTrackingModel
from ..recognition_model import RecognitionModel
from ..setup import ModelSetup
from ..threshold_controls import ThresholdControls
from .model_overrides import ConceptTrackingOverrides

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
    OVERRIDES: ClassVar[type[ModelOverrides]] = ConceptTrackingOverrides
    MODE: ClassVar[SegmentationMode] = SegmentationMode.CONCEPT_TRACKING
    SECTION_KEY: ClassVar[str] = SegmentationMode.CONCEPT_TRACKING.section_key
    FAMILY_NAME: ClassVar[str] = "sam3"

    def __init__(
        self, preset: ModelPreset, settings: ConceptTrackerSettings, mark_model: ObjectTrackingModel | None = None
    ) -> None:
        """
        Keep the preset and its settings.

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
    def _of_section(cls, preset: ModelPreset, section: DictConfig) -> Self:
        """Build the concept tracker settings of the ``concept_tracker`` section."""
        return cls(preset, DataclassInitializer.build(ConceptTrackerSettings, section))

    @property
    def _declared_backend(self) -> str:
        """SAM 3, the only family concept tracking runs."""
        return f"{self.MODE.backend_prefix}{self.FAMILY_NAME}"

    def with_mark_model(self, mark_model: ObjectTrackingModel) -> "ConceptTrackingModel":
        """
        Build the same model also following the objects marked on the frames.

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
    def _engine_settings(self) -> EngineSettings:
        return self._settings

    @property
    def supported_query_kinds(self) -> frozenset[QueryKind]:
        """Phrases and reference images, and object marks with an object tracker."""
        mark_kinds: frozenset[QueryKind] = frozenset() if self._mark_model is None else frozenset({QueryKind.MARK})
        return frozenset({QueryKind.TEXT, QueryKind.VISUAL}) | mark_kinds

    @property
    def is_sequential(self) -> bool:
        """Always true: the frames of a video are followed in order."""
        return True

    @property
    def options(self) -> tuple[ProfileOption, ...]:
        """Thresholds of the detections and of the tracks."""
        return (
            ProfileOption("Conf", self.format_threshold(self._settings.confidence_threshold)),
            ProfileOption("Track score", self.format_threshold(self._settings.tracker_score_threshold)),
        )

    @property
    def overrides(self) -> ConceptTrackingOverrides:
        """Detection confidence threshold of the settings."""
        return ConceptTrackingOverrides(confidence_threshold=self._settings.confidence_threshold)

    @property
    def usage_description(self) -> str:
        """What is followed, and whether marked objects are too."""
        description: str = "Detects every instance of the prompts and follows it through the video."
        if self._mark_model is None:
            return description
        return f"{description} Objects marked on any frame are followed too."

    @property
    def threshold_controls(self) -> ThresholdControls:
        """Confidence threshold read while tracking."""
        return ThresholdControls(confidence_label="Conf.", is_nms_shown=False, is_minimum_confidence_shown=False)

    def customized(
        self, setup: ModelSetup, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "ConceptTrackingModel":
        """
        Apply the device, precision and overrides of a setup to the preset.

        Parameters
        ----------
        setup : ModelSetup
            Device, precision, and ``ConceptTrackingOverrides`` of the detection confidence threshold to use; the
            object tracker of marked objects runs on the same device and precision with its own minimum presence.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        ConceptTrackingModel
            Model with the overrides applied.

        Raises
        ------
        TypeError
            If the overrides belong to another kind of model.
        """
        overrides: ConceptTrackingOverrides = self.own_overrides(setup.overrides, ConceptTrackingOverrides)
        settings: ConceptTrackerSettings = replace(
            self._settings,
            device=Device(setup.device.value),
            precision=Precision(setup.precision.value),
            confidence_threshold=(
                self._settings.confidence_threshold
                if overrides.confidence_threshold is None
                else overrides.confidence_threshold
            ),
        )
        mark_model: ObjectTrackingModel | None = (
            None
            if self._mark_model is None
            else self._mark_model.customized(
                replace(
                    self._mark_model.as_setup(),
                    device=setup.device,
                    precision=setup.precision,
                    overrides=ObjectTrackingOverrides(),
                ),
                box_detector_of,
            )
        )
        return ConceptTrackingModel(self.preset, settings, mark_model)

    def with_marks_read_by(self, model_of: Callable[[str], RecognitionModel | None]) -> "ConceptTrackingModel":
        """Also follow the objects marked on the frames with the object tracker of the family, if shipped."""
        mark_model: RecognitionModel | None = model_of(
            SegmentationUsage.of_backend(self.backend).mark_backend_of(SegmentationUsage.family_of(self.backend))
        )
        if not isinstance(mark_model, ObjectTrackingModel):
            return self
        return self.with_mark_model(mark_model)

    def build_recognizer(self) -> "Recognizer[ConceptTrackingModel]":
        """Load the concept tracker."""
        from .recognizer import ConceptTrackingRecognizer

        return ConceptTrackingRecognizer(self)
