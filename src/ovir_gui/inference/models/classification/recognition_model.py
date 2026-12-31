from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, Self

from dataclass_initializer import DataclassInitializer
from image_encoding import EncoderBackend, EncoderSettings
from omegaconf import DictConfig
from open_vocabulary_classification import (
    AggregationMethod,
    AggregationStep,
    AggregationTiming,
    AggregationUnit,
    ClassifierSettings,
    PromptAggregation,
    ScoreActivation,
)

from ....prompting import QueryKind
from ....results import LabelMode, RecognitionTask
from ...model_settings.engine import EngineSettings
from ...model_settings.setup import ModelSetup
from ...model_settings.threshold_controls import ThresholdControls
from ...presets.backend_traits import BackendTraits
from ...presets.model import ModelPreset
from ...profiles.option import ProfileOption
from ..model_overrides import ModelOverrides
from ..recognition_model import RecognitionModel
from .image_pooling import ImagePooling
from .model_overrides import ClassificationOverrides

if TYPE_CHECKING:
    from ..detection.recognition_model import DetectionModel
    from ..recognizer import Recognizer


class ClassificationModel(RecognitionModel):
    """
    Open-vocabulary image classifier of ``open_vocabulary_classification`` (CLIP, SigLIP and their variants).

    Classifiers take phrases and reference images; the image pooling can be chosen among those the backend offers,
    and large pictures can be classified on a grid of overlapping tiles so that small objects count. Every phrase is
    filled into every text template, and the ``PromptAggregation`` of the settings merges the prompts and templates of
    every class. Its steps on text vectors are an option of the profile, since they change what a picture is compared
    with; its steps on similarities are not: results keep the logit of every text vector and are scored again when
    they change.
    """

    TASK: ClassVar[RecognitionTask] = RecognitionTask.CLASSIFICATION
    SECTION_KEY: ClassVar[str] = "classifier"
    OVERRIDES: ClassVar[type[ModelOverrides]] = ClassificationOverrides

    def __init__(
        self,
        preset: ModelPreset,
        settings: ClassifierSettings,
        tiling_grid_sizes: tuple[int, ...] = (),
    ) -> None:
        """
        Keep the preset and its settings.

        Parameters
        ----------
        preset : ModelPreset
            Preset the settings were read from.
        settings : ClassifierSettings
            Library settings, possibly overridden.
        tiling_grid_sizes : tuple[int, ...], optional
            Grids each picture is also classified on besides the whole picture, each by its tiles along a side in
            increasing order; ``()`` classifies the whole picture only.
        """
        super().__init__(preset)
        self._settings: ClassifierSettings = settings
        self._tiling_grid_sizes: tuple[int, ...] = tiling_grid_sizes

    @classmethod
    def _of_section(cls, preset: ModelPreset, section: DictConfig) -> Self:
        """Build the classifier settings of the ``classifier`` section."""
        return cls(preset, DataclassInitializer.build(ClassifierSettings, section))

    @property
    def _declared_backend(self) -> str:
        return self._settings.encoder.backend.value

    @classmethod
    def traits_of(cls, backend: str) -> BackendTraits:
        """Image poolings of the classifier family."""
        return BackendTraits(image_poolings=cls.image_poolings_of(backend), is_box_prompted=False)

    @staticmethod
    def image_poolings_of(backend: str) -> tuple[str, ...]:
        """
        Image poolings a classifier family offers.

        Parameters
        ----------
        backend : str
            Classifier family.

        Returns
        -------
        tuple[str, ...]
            Pooling values, sorted.
        """
        return tuple(sorted(pooling.value for pooling in ImagePooling.offered_by(EncoderBackend(backend))))

    @staticmethod
    def score_activation_of(backend: str) -> ScoreActivation:
        """
        Activation turning the logits of a classifier family into scores.

        Parameters
        ----------
        backend : str
            Classifier family.

        Returns
        -------
        ScoreActivation
            Softmax over the classes (CLIP) or sigmoid of every class (SigLIP).

        Raises
        ------
        ValueError
            If the family is unknown.
        """
        return ScoreActivation.of(EncoderBackend(backend))

    @staticmethod
    def native_label_mode_of(backend: str) -> LabelMode:
        """
        Label mode the scores of a classifier family are made for.

        Parameters
        ----------
        backend : str
            Classifier family.

        Returns
        -------
        LabelMode
            Single-label for a softmax over the classes (CLIP), multi-label for a sigmoid of every class (SigLIP).

        Raises
        ------
        ValueError
            If the family is unknown.
        """
        match ClassificationModel.score_activation_of(backend):
            case ScoreActivation.SOFTMAX:
                return LabelMode.SINGLE_LABEL
            case ScoreActivation.SIGMOID:
                return LabelMode.MULTI_LABEL

    @property
    def settings(self) -> ClassifierSettings:
        """
        Library settings.

        Returns
        -------
        ClassifierSettings
            Settings with overrides applied.
        """
        return self._settings

    @property
    def _engine_settings(self) -> EngineSettings:
        return self._settings.encoder

    @property
    def batch_size(self) -> int:
        """Images per forward pass of the settings."""
        return self._settings.encoder.execution.batch_size

    @property
    def supported_query_kinds(self) -> frozenset[QueryKind]:
        """Phrases and reference images."""
        return frozenset({QueryKind.TEXT, QueryKind.VISUAL})

    @property
    def threshold_controls(self) -> ThresholdControls:
        """
        Threshold settings of the review.

        Returns
        -------
        ThresholdControls
            Class minimums deciding which classes label a picture; no NMS.
        """
        return ThresholdControls(confidence_label=None, is_nms_shown=False, is_minimum_confidence_shown=True)

    @property
    def options(self) -> tuple[ProfileOption, ...]:
        """Pooling, text templates, tiling and the steps on text vectors."""
        return (
            ProfileOption("Pooling", self._image_pooling.value),
            ProfileOption("Templates", " | ".join(self._settings.text_templates)),
            ProfileOption(
                "Tiling",
                " + ".join(f"{size}x{size}" for size in self._tiling_grid_sizes) if self._tiling_grid_sizes else "off",
            ),
            *self._text_vector_options(),
        )

    @staticmethod
    def unit_title_of(unit: AggregationUnit) -> str:
        """
        Name of what an aggregation step merges, as the settings show it.

        Parameters
        ----------
        unit : AggregationUnit
            Which entries of a class a step merges.

        Returns
        -------
        str
            E.g. ``"Templates"``.
        """
        match unit:
            case AggregationUnit.TEMPLATE:
                return "Templates"
            case AggregationUnit.PROMPT:
                return "Prompts"
            case AggregationUnit.TEMPLATE_AND_PROMPT:
                return "Templates & prompts"

    @staticmethod
    def method_title_of(method: AggregationMethod) -> str:
        """
        Name of how an aggregation step merges, as the settings show it.

        Parameters
        ----------
        method : AggregationMethod
            How the members of a group become one.

        Returns
        -------
        str
            E.g. ``"LogSumExp"``.
        """
        match method:
            case AggregationMethod.MEAN:
                return "Mean"
            case AggregationMethod.MAX:
                return "Max"
            case AggregationMethod.MEDIAN:
                return "Median"
            case AggregationMethod.MIN:
                return "Min"
            case AggregationMethod.LOGSUMEXP:
                return "LogSumExp"

    @property
    def _image_pooling(self) -> ImagePooling:
        return ImagePooling.from_encoder_settings(self._settings.encoder)

    def _text_vector_options(self) -> tuple[ProfileOption, ...]:
        steps: tuple[AggregationStep, ...] = self._settings.aggregation.steps_at(AggregationTiming.EMBEDDING)
        if not steps:
            return ()
        return (ProfileOption("Text vectors", " → ".join(self.unit_title_of(step.unit) for step in steps)),)

    @property
    def tiling_grid_sizes(self) -> tuple[int, ...]:
        """
        Grids each picture is also classified on, each by its tiles along a side.

        Returns
        -------
        tuple[int, ...]
            Increasing grid sizes; ``()`` when only the whole picture is classified.
        """
        return self._tiling_grid_sizes

    @property
    def text_templates(self) -> tuple[str, ...]:
        """
        Templates every phrase is filled into.

        Returns
        -------
        tuple[str, ...]
            Templates of the preset.
        """
        return self._settings.text_templates

    @property
    def score_activation(self) -> ScoreActivation:
        """
        Activation turning the logits of the classifier into scores.

        Returns
        -------
        ScoreActivation
            Softmax over the candidates (CLIP) or sigmoid of every candidate (SigLIP).
        """
        return ScoreActivation.of(self._settings.encoder.backend)

    @property
    def aggregation(self) -> PromptAggregation:
        """
        How the prompts and templates of every class become its score.

        Returns
        -------
        PromptAggregation
            Aggregation of the selection, or of the preset unless chosen.
        """
        return self._settings.aggregation

    def loading_signature(self) -> tuple[str, ...]:
        """Add the image pooling, which is part of the loaded model."""
        return (*super().loading_signature(), self._image_pooling.value)

    @property
    def overrides(self) -> ClassificationOverrides:
        """Pooling, tiling, text templates, aggregation and batch size of the settings."""
        return ClassificationOverrides(
            image_pooling=self._image_pooling.value,
            tiling_grid_sizes=self._tiling_grid_sizes,
            text_templates=self._settings.text_templates,
            aggregation=self._settings.aggregation,
            batch_size=self._settings.encoder.execution.batch_size,
        )

    def fitted(self, overrides: ModelOverrides) -> ClassificationOverrides:
        """Return the overrides unchanged once their pooling is one the family offers."""
        own: ClassificationOverrides = self.own_overrides(overrides, ClassificationOverrides)
        poolings: tuple[str, ...] = self.image_poolings_of(self.backend)
        if own.image_pooling is not None and own.image_pooling not in poolings:
            raise ValueError(f"{self.backend} offers the poolings {', '.join(poolings)}.")
        return own

    def customized(
        self, setup: ModelSetup, box_detector_of: Callable[[str], "DetectionModel"]
    ) -> "ClassificationModel":
        """
        Apply the device, precision and overrides of a setup to the preset.

        Parameters
        ----------
        setup : ModelSetup
            Device, precision, and ``ClassificationOverrides`` of pooling, tiling, text templates, their aggregation
            and batch size to use.
        box_detector_of : Callable[[str], DetectionModel]
            Not read; the model has no box detector.

        Returns
        -------
        ClassificationModel
            Model with the overrides applied.

        Raises
        ------
        TypeError
            If the overrides belong to another kind of model.
        ValueError
            If the pooling is not offered by the backend or a text template is malformed.
        """
        overrides: ClassificationOverrides = self.own_overrides(setup.overrides, ClassificationOverrides)
        pooling: ImagePooling = (
            self._image_pooling if overrides.image_pooling is None else ImagePooling(overrides.image_pooling)
        )
        encoder: EncoderSettings = replace(
            pooling.applied_to(self._settings.encoder),
            execution=self.execution_of(
                self._settings.encoder.execution, setup.device, setup.precision, overrides.batch_size
            ),
        )
        return ClassificationModel(
            self.preset,
            replace(
                self._settings,
                encoder=encoder,
                text_templates=self._settings.text_templates
                if overrides.text_templates is None
                else overrides.text_templates,
                aggregation=self._settings.aggregation if overrides.aggregation is None else overrides.aggregation,
            ),
            overrides.tiling_grid_sizes,
        )

    def build_recognizer(self) -> "Recognizer[ClassificationModel]":
        """Load the classifier."""
        from .recognizer import ClassificationRecognizer

        return ClassificationRecognizer(self)
