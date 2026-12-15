from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar

from dataclass_initializer import DataclassInitializer
from omegaconf import DictConfig
from open_vocabulary_detector import DetectionThresholds, DetectorBackend, DetectorSettings, Device, Precision

from ....prompting import QueryKind
from ....results import RecognitionTask
from ...compute.precision import ComputePrecision
from ...licensing.dependency import LicensedDependency
from ...presets.model import ModelPreset
from ...presets.selection import ModelSelection
from ...profiles.option import ProfileOption
from ..engine_settings import EngineSettings
from ..recognition_model import RecognitionModel
from ..threshold_controls import ThresholdControls

if TYPE_CHECKING:
    from ..recognizer import Recognizer


class DetectionModel(RecognitionModel):
    """
    Open-vocabulary object detector of ``open_vocabulary_detector``.

    Detections are kept down to a low confidence floor, so the minimum confidence is tuned afterwards through the
    class minimums without recognizing again. The NMS threshold is read at inference time, so changing it reuses the
    loaded model.
    """

    TASK: ClassVar[RecognitionTask] = RecognitionTask.DETECTION
    SECTION_KEY: ClassVar[str] = "detector"
    CONFIDENCE_FLOOR: ClassVar[float] = 0.05

    def __init__(self, preset: ModelPreset, settings: DetectorSettings) -> None:
        """
        Keep the preset and its settings.

        Parameters
        ----------
        preset : ModelPreset
            Preset the settings were read from.
        settings : DetectorSettings
            Library settings, possibly overridden.
        """
        super().__init__(preset)
        self._settings: DetectorSettings = settings

    @classmethod
    def from_preset(cls, preset: ModelPreset) -> "DetectionModel":
        """
        Read a detection preset.

        Parameters
        ----------
        preset : ModelPreset
            YAML preset with a ``detector`` section.

        Returns
        -------
        DetectionModel
            Model of the preset.

        Raises
        ------
        KeyError
            If the section is missing.
        ValueError
            If the section does not describe valid settings of the preset's backend.
        """
        section: DictConfig = preset.read_section(cls.SECTION_KEY)
        settings: DetectorSettings = DataclassInitializer.build(DetectorSettings, section)
        preset.require_backend(settings.backend.value)
        return cls(preset, settings)

    @staticmethod
    def query_kinds_of(backend: DetectorBackend) -> frozenset[QueryKind]:
        """
        Query kinds a detector family accepts.

        Parameters
        ----------
        backend : DetectorBackend
            Detector family.

        Returns
        -------
        frozenset[QueryKind]
            Accepted kinds.
        """
        return frozenset(QueryKind(kind.value) for kind in backend.supported_prompt_kinds)

    @staticmethod
    def precisions_of(backend: DetectorBackend) -> tuple[ComputePrecision, ...]:
        """
        Precisions a detector family runs in.

        Parameters
        ----------
        backend : DetectorBackend
            Detector family.

        Returns
        -------
        tuple[ComputePrecision, ...]
            Precisions in display order; YOLO-World and YOLOE run on Ultralytics, which offers no bfloat16.
        """
        match backend:
            case DetectorBackend.YOLO_WORLD | DetectorBackend.YOLOE:
                return (ComputePrecision.FLOAT32, ComputePrecision.FLOAT16)
            case _:
                return tuple(ComputePrecision)

    @property
    def settings(self) -> DetectorSettings:
        """
        Library settings.

        Returns
        -------
        DetectorSettings
            Settings with overrides applied.
        """
        return self._settings

    @property
    def _engine_settings(self) -> EngineSettings:
        return self._settings

    @property
    def supported_precisions(self) -> tuple[ComputePrecision, ...]:
        """Precisions of the detector family."""
        return self.precisions_of(self._settings.backend)

    @property
    def batch_size(self) -> int:
        """Images per forward pass of the settings."""
        return self._settings.batch_size

    @property
    def supported_query_kinds(self) -> frozenset[QueryKind]:
        """Query kinds of the detector family."""
        return self.query_kinds_of(self._settings.backend)

    @property
    def licensed_dependencies(self) -> frozenset[LicensedDependency]:
        """Ultralytics for YOLO-World and YOLOE."""
        dependency: LicensedDependency | None = LicensedDependency.of_detector_backend(self._settings.backend)
        return frozenset() if dependency is None else frozenset({dependency})

    @property
    def options(self) -> tuple[ProfileOption, ...]:
        """NMS threshold of the detections."""
        return (ProfileOption("NMS", self.format_threshold(self._settings.thresholds.nms_iou_threshold)),)

    def as_selection(self) -> ModelSelection:
        """Add the NMS threshold and batch size."""
        return replace(
            super().as_selection(),
            nms_iou_threshold=self._settings.thresholds.nms_iou_threshold,
            batch_size=self._settings.batch_size,
        )

    @property
    def threshold_controls(self) -> ThresholdControls:
        """NMS, and the minimum confidence applied by the review."""
        return ThresholdControls(confidence_label=None, is_nms_shown=True, is_minimum_confidence_shown=True)

    def fitted(self, selection: ModelSelection) -> ModelSelection:
        """Clear the confidence threshold, which the minimums of the review replace."""
        return replace(selection, confidence_threshold=None)

    def customized(
        self, selection: ModelSelection, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "DetectionModel":
        """
        Apply the overrides of a selection to the preset, keeping detections down to the confidence floor.

        Parameters
        ----------
        selection : ModelSelection
            Device, precision, NMS threshold and batch size to use.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        DetectionModel
            Model with the overrides applied.
        """
        thresholds: DetectionThresholds = DetectionThresholds(
            confidence_threshold=min(self._settings.thresholds.confidence_threshold, self.CONFIDENCE_FLOOR),
            nms_iou_threshold=selection.nms_iou_threshold,
        )
        return DetectionModel(
            self.preset,
            replace(
                self._settings,
                device=Device(selection.device.value),
                precision=Precision(selection.precision.value),
                thresholds=thresholds,
                batch_size=self._settings.batch_size if selection.batch_size is None else selection.batch_size,
            ),
        )

    def build_recognizer(self) -> "Recognizer[DetectionModel]":
        """Load the detector."""
        from .recognizer import DetectionRecognizer

        return DetectionRecognizer(self)
