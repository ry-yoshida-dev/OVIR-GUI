import copy
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, Self

from inference_engine import Device, Precision, RuntimeSettings
from omegaconf import DictConfig
from open_vocabulary_classification import PromptAggregation, ScoreActivation

from ...prompting import PromptMode, QueryKind
from ...results import RecognitionTask
from ..compute.device import ComputeDevice
from ..compute.precision import ComputePrecision
from ..licensing.dependency import LicensedDependency
from ..model_settings.engine import EngineSettings
from ..model_settings.setup import ModelSetup
from ..model_settings.threshold_controls import ThresholdControls
from ..presets.backend_traits import BackendTraits
from ..presets.model import ModelPreset
from ..presets.selection import ModelSelection
from ..profiles.model import ModelProfile
from ..profiles.option import ProfileOption
from ..weights.declared import DeclaredWeights
from .model_overrides import ModelOverrides

if TYPE_CHECKING:
    from .detection.recognition_model import DetectionModel
    from .recognizer import Recognizer


class RecognitionModel(ABC):
    """
    Settings of one model of a model library, seen the same way for every task.

    Each subclass wraps the settings type of its library and is the only place that knows it, together with the
    matching ``Recognizer``. Instances are immutable; overrides produce a new model. Every subclass reads its preset
    the same way, through ``from_preset``, and only tells how its section becomes settings. Its ``OVERRIDES`` type
    holds the values of its preset the user can change, and nothing of other kinds of model.
    """

    TASK: ClassVar[RecognitionTask]
    SECTION_KEY: ClassVar[str]
    OVERRIDES: ClassVar[type[ModelOverrides]]

    def __init__(self, preset: ModelPreset) -> None:
        """
        Keep the preset and its settings.

        Parameters
        ----------
        preset : ModelPreset
            Preset the settings were read from.

        Raises
        ------
        ValueError
            If the preset belongs to another task.
        """
        if preset.task is not self.TASK:
            raise ValueError(f"{type(self).__name__} needs a {self.TASK.value} preset. got {preset.label}")
        self._preset: ModelPreset = preset
        self._picture_long_side_limit: int | None = None

    @classmethod
    def from_preset(cls, preset: ModelPreset) -> Self:
        """
        Read a preset: build the model from its ``SECTION_KEY`` section and check the backend the settings name.

        Parameters
        ----------
        preset : ModelPreset
            YAML preset with the section of the class.

        Returns
        -------
        Self
            Model of the preset.

        Raises
        ------
        KeyError
            If the section is missing.
        TypeError
            If the section, or a mapping within it, is not a mapping.
        ValueError
            If the section does not describe valid settings of the preset's backend, or the preset belongs to another
            task.
        """
        model: Self = cls._of_section(preset, preset.read_section(cls.SECTION_KEY))
        preset.require_backend(model._declared_backend)
        return model

    @classmethod
    @abstractmethod
    def _of_section(cls, preset: ModelPreset, section: DictConfig) -> Self:
        """Build the model of the preset from its section."""

    @property
    @abstractmethod
    def _declared_backend(self) -> str:
        """Backend the settings name, with the prefix of its segmentation interface."""

    @classmethod
    def traits_of(cls, backend: str) -> BackendTraits:
        """
        Options a backend of this model offers, read from its name without loading a preset.

        Parameters
        ----------
        backend : str
            Backend of a preset of this model.

        Returns
        -------
        BackendTraits
            No image pooling and no detector boxes unless a subclass offers them.

        Raises
        ------
        ValueError
            If a subclass does not know the backend.
        """
        return BackendTraits(image_poolings=(), is_box_prompted=False)

    @property
    def preset(self) -> ModelPreset:
        """
        Preset the settings were read from.

        Returns
        -------
        ModelPreset
            Preset given at construction.
        """
        return self._preset

    @property
    def task(self) -> RecognitionTask:
        """
        Task of the model.

        Returns
        -------
        RecognitionTask
            ``TASK`` of the class.
        """
        return self.TASK

    @property
    def backend(self) -> str:
        """
        Model family.

        Returns
        -------
        str
            Backend of the preset.
        """
        return self._preset.backend

    @property
    @abstractmethod
    def _engine_settings(self) -> EngineSettings:
        """Library settings holding the checkpoint and how it runs."""

    @property
    def weights_path(self) -> str:
        """
        Checkpoint the model loads.

        Returns
        -------
        str
            Hub id, or the file name of an Ultralytics checkpoint.
        """
        return DeclaredWeights.path_of(self._engine_settings.weights)

    @property
    def downloaded_weights_paths(self) -> tuple[str, ...]:
        """
        Every checkpoint loading the model may download.

        Returns
        -------
        tuple[str, ...]
            ``weights_path`` unless a subclass loads other models with it.
        """
        return (self.weights_path,)

    @property
    def device(self) -> ComputeDevice:
        """
        Device the model runs on.

        Returns
        -------
        ComputeDevice
            Requested device.
        """
        return ComputeDevice(self._engine_settings.execution.device.value)

    @property
    def precision(self) -> ComputePrecision:
        """
        Floating-point type the model runs in.

        Returns
        -------
        ComputePrecision
            Requested precision.
        """
        return ComputePrecision(self._engine_settings.execution.precision.value)

    @property
    def supported_precisions(self) -> tuple[ComputePrecision, ...]:
        """
        Precisions the model library offers.

        Returns
        -------
        tuple[ComputePrecision, ...]
            Every precision in display order, unless a subclass lacks some.
        """
        return tuple(ComputePrecision)

    @property
    def batch_size(self) -> int:
        """
        Images per forward pass.

        Returns
        -------
        int
            One unless a subclass recognizes mini-batches.
        """
        return 1

    @property
    def picture_long_side_limit(self) -> int | None:
        """
        Pixels the long side of a recognized picture may have at most.

        Returns
        -------
        int | None
            Limit larger pictures are shrunk to before recognition; ``None`` recognizes them at full size.
        """
        return self._picture_long_side_limit

    def with_picture_long_side_limit(self, limit: int | None) -> Self:
        """
        Change the size larger pictures are shrunk to before recognition.

        Parameters
        ----------
        limit : int | None
            Pixels the long side may have at most, or ``None`` for full size.

        Returns
        -------
        Self
            Copy of this model with the limit; the loaded weights stay usable, as the limit is applied to the pictures.
        """
        changed: Self = copy.copy(self)
        changed._picture_long_side_limit = limit
        return changed

    @property
    @abstractmethod
    def supported_query_kinds(self) -> frozenset[QueryKind]:
        """
        Query kinds the model accepts.

        Returns
        -------
        frozenset[QueryKind]
            E.g. ``TEXT`` and ``VISUAL``; ``MARK`` for models segmenting marked objects, empty for automatic mask
            generation.
        """

    @property
    def prompt_mode(self) -> PromptMode:
        """
        How the model is told what to recognize.

        Returns
        -------
        PromptMode
            ``CLASSES`` unless a subclass segments marked objects or every region.
        """
        return PromptMode.CLASSES

    @property
    def is_sequential(self) -> bool:
        """
        Whether the model follows objects through a video, reading its frames in order with a memory of the past.

        Returns
        -------
        bool
            False unless a subclass tracks.
        """
        return False

    @property
    def licensed_dependencies(self) -> frozenset[LicensedDependency]:
        """
        Optional modules of restrictive licenses the model is imported from.

        Returns
        -------
        frozenset[LicensedDependency]
            Empty unless a subclass runs a model of such a module.
        """
        return frozenset()

    @property
    def is_point_supported(self) -> bool:
        """
        Whether clicked points of a mark reach the model, rather than boxes only.

        Returns
        -------
        bool
            True unless a subclass takes boxes only.
        """
        return True

    @property
    def text_templates(self) -> tuple[str, ...] | None:
        """
        Templates every phrase is filled into.

        Returns
        -------
        tuple[str, ...] | None
            ``None`` unless a subclass fills phrases into templates.
        """
        return None

    @property
    def aggregation(self) -> PromptAggregation | None:
        """
        How the prompts and templates of every class become its score.

        Returns
        -------
        PromptAggregation | None
            ``None`` unless a subclass aggregates prompts and templates.
        """
        return None

    @property
    def score_activation(self) -> ScoreActivation | None:
        """
        Activation turning the logits of the model into scores.

        Returns
        -------
        ScoreActivation | None
            ``None`` unless a subclass scores classes from logits.
        """
        return None

    @property
    def usage_description(self) -> str:
        """
        How the user tells the model what to recognize, shown next to the model settings.

        Returns
        -------
        str
            Empty unless a subclass needs explaining.
        """
        return ""

    @property
    def threshold_controls(self) -> ThresholdControls:
        """
        Threshold settings the model reads, shown with the model settings.

        Returns
        -------
        ThresholdControls
            No threshold unless a subclass reads some.
        """
        return ThresholdControls(confidence_label=None, is_nms_shown=False, is_minimum_confidence_shown=False)

    @property
    @abstractmethod
    def options(self) -> tuple[ProfileOption, ...]:
        """
        Settings telling results of this model apart, besides device and precision.

        Returns
        -------
        tuple[ProfileOption, ...]
            Task-specific options.
        """

    def loading_signature(self) -> tuple[str, ...]:
        """
        Tell what a loaded model depends on; models with equal signatures share loaded weights.

        Returns
        -------
        tuple[str, ...]
            Task, backend, checkpoint, device and precision; a subclass adds what else requires reloading.
        """
        return (self.TASK.value, self.backend, self.weights_path, self.device.value, self.precision.value)

    @property
    @abstractmethod
    def overrides(self) -> ModelOverrides:
        """
        Overrides reproducing these settings.

        Returns
        -------
        ModelOverrides
            Values of the settings, of the ``OVERRIDES`` type.
        """

    def as_setup(self) -> ModelSetup:
        """
        Build the setup reproducing these settings.

        Returns
        -------
        ModelSetup
            Preset with its device, precision and ``overrides``.
        """
        return ModelSetup(
            task=self.TASK,
            backend=self.backend,
            preset_name=self._preset.name,
            device=self.device,
            precision=self.precision,
            overrides=self.overrides,
            picture_long_side_limit=self._picture_long_side_limit,
        )

    def setup_of(self, selection: ModelSelection) -> ModelSetup:
        """
        Read the flat selection of this model's preset, as saved or sent, keeping only the values this model reads.

        Parameters
        ----------
        selection : ModelSelection
            Selection of the preset of this model.

        Returns
        -------
        ModelSetup
            Preset, device and precision of the selection with its overrides of the ``OVERRIDES`` type, fitted to
            this model.

        Raises
        ------
        ValueError
            If a value of the selection is invalid for this kind of model or not offered by this model.
        """
        return ModelSetup(
            task=selection.task,
            backend=selection.backend,
            preset_name=selection.preset_name,
            device=selection.device,
            precision=selection.precision,
            overrides=self.fitted(self.OVERRIDES.of_selection(selection)),
            picture_long_side_limit=selection.picture_long_side_limit,
        )

    def fitted(self, overrides: ModelOverrides) -> ModelOverrides:
        """
        Clear the overrides this model cannot use.

        Parameters
        ----------
        overrides : ModelOverrides
            Overrides of the ``OVERRIDES`` type.

        Returns
        -------
        ModelOverrides
            ``overrides`` unless a subclass ignores some of them.

        Raises
        ------
        ValueError
            If a subclass does not offer a value of the overrides.
        """
        return overrides

    @staticmethod
    def own_overrides[OverridesType: ModelOverrides](
        overrides: ModelOverrides, kind: type[OverridesType]
    ) -> OverridesType:
        """
        Check that overrides are of the type of a model class.

        Parameters
        ----------
        overrides : ModelOverrides
            Overrides given to a model.
        kind : type[OverridesType]
            ``OVERRIDES`` of the model class.

        Returns
        -------
        OverridesType
            ``overrides``.

        Raises
        ------
        TypeError
            If the overrides belong to another kind of model.
        """
        if not isinstance(overrides, kind):
            raise TypeError(f"{kind.__name__} are needed. got {type(overrides).__name__}")
        return overrides

    @staticmethod
    def execution_of(
        execution: RuntimeSettings, device: ComputeDevice, precision: ComputePrecision, batch_size: int | None = None
    ) -> RuntimeSettings:
        """
        Change what the user can choose of how a library runs a model.

        Parameters
        ----------
        execution : RuntimeSettings
            Execution of the preset.
        device : ComputeDevice
            Device to run on.
        precision : ComputePrecision
            Floating-point type to run in.
        batch_size : int | None
            Images per forward pass; ``None`` keeps the preset's.

        Returns
        -------
        RuntimeSettings
            Copy with the choices applied.
        """
        return replace(
            execution,
            device=Device(device.value),
            precision=Precision(precision.value),
            batch_size=execution.batch_size if batch_size is None else batch_size,
        )

    @abstractmethod
    def customized(self, setup: ModelSetup, box_detector_of: Callable[[str], "DetectionModel"]) -> "RecognitionModel":
        """
        Apply the device, precision and overrides of a setup to the preset.

        Parameters
        ----------
        setup : ModelSetup
            Setup of the preset of this model, whose overrides are of the ``OVERRIDES`` type.
        box_detector_of : Callable[[str], DetectionModel]
            Detection preset of a box detector label, read only by models masking the boxes of a detector.

        Returns
        -------
        RecognitionModel
            Model with the overrides applied.

        Raises
        ------
        TypeError
            If the overrides belong to another kind of model.
        """

    def with_marks_read_by(self, model_of: Callable[[str], "RecognitionModel | None"]) -> "RecognitionModel":
        """
        Build the same model also taking the objects marked on the pictures, read by its family's mark model.

        Parameters
        ----------
        model_of : Callable[[str], RecognitionModel | None]
            Model of the same preset name under another backend, or ``None`` when the library ships none.

        Returns
        -------
        RecognitionModel
            This model unless a subclass reading class queries also takes object marks.
        """
        return self

    @abstractmethod
    def build_recognizer(self) -> "Recognizer[RecognitionModel]":
        """
        Load the model.

        Returns
        -------
        Recognizer[RecognitionModel]
            Loaded model ready to recognize.
        """

    def profile(self) -> ModelProfile:
        """
        Profile of the results this model recognizes.

        Returns
        -------
        ModelProfile
            Task, model, device, precision and options, ending with the long side limit when pictures are shrunk,
            since shrunk pictures give other results; without one, profiles stay those saved before shrinking existed.
        """
        limit: int | None = self._picture_long_side_limit
        return ModelProfile(
            task=self.TASK,
            backend=self.backend,
            model_name=self._preset.name,
            weights_path=self.weights_path,
            device=self.device.value,
            precision=self.precision.short_name,
            options=self.options if limit is None else (*self.options, ProfileOption("Size", f"≤{limit}px")),
            query_kinds=self.supported_query_kinds,
            is_sequential=self.is_sequential,
        )

    @staticmethod
    def format_threshold(value: float | None) -> str:
        """
        Threshold as shown in profiles.

        Parameters
        ----------
        value : float | None
            Threshold, or ``None`` when disabled.

        Returns
        -------
        str
            Shortest decimal form, or ``"off"``.
        """
        return "off" if value is None else f"{value:g}"
