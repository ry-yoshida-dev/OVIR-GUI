from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING

from ...prompting import QueryKind
from ..models.model_overrides import ModelOverrides
from ..models.recognition_model import RecognitionModel
from ..presets.segmentation_usage import SegmentationUsage
from .setup import ModelSetup

if TYPE_CHECKING:
    from ..models.detection.recognition_model import DetectionModel


class MarkModelResolver:
    """
    Resolves the model reading object marks for a model reading class queries: the one of its family that takes marks.

    The segmenters and the concept tracker find that model the same way and run it on their own device and precision;
    only the kind of mark model and the overrides it runs with differ.
    """

    @staticmethod
    def found[MarkModel: RecognitionModel](
        backend: str, model_of: Callable[[str], RecognitionModel | None], kind: type[MarkModel]
    ) -> MarkModel | None:
        """
        Model of the family of a backend reading object marks.

        Parameters
        ----------
        backend : str
            Backend of the model reading class queries.
        model_of : Callable[[str], RecognitionModel | None]
            Model of the same preset name under another backend, or ``None`` when the library ships none.
        kind : type[MarkModel]
            Kind of model reading the marks.

        Returns
        -------
        MarkModel | None
            Mark model of the family; ``None`` when the library ships none of that kind.
        """
        mark_model: RecognitionModel | None = model_of(
            SegmentationUsage.of_backend(backend).mark_backend_of(SegmentationUsage.family_of(backend))
        )
        return mark_model if isinstance(mark_model, kind) else None

    @staticmethod
    def customized[MarkModel: RecognitionModel](
        mark_model: MarkModel | None,
        setup: ModelSetup,
        overrides: ModelOverrides,
        box_detector_of: Callable[[str], "DetectionModel"],
    ) -> MarkModel | None:
        """
        Run a mark model on the device and in the precision of the model it reads marks for.

        Parameters
        ----------
        mark_model : MarkModel | None
            Mark model of the preset; ``None`` when the model takes no object marks.
        setup : ModelSetup
            Setup of the model reading class queries, giving the device and precision.
        overrides : ModelOverrides
            Overrides of the mark model's own kind.
        box_detector_of : Callable[[str], DetectionModel]
            Detection preset of a box detector label, passed on to the mark model.

        Returns
        -------
        MarkModel | None
            Mark model with the device, precision and overrides applied; ``None`` without a mark model.

        Raises
        ------
        TypeError
            If the overrides belong to another kind of model, or the customized model is of another kind.
        """
        if mark_model is None:
            return None
        customized: RecognitionModel = mark_model.customized(
            replace(mark_model.as_setup(), device=setup.device, precision=setup.precision, overrides=overrides),
            box_detector_of,
        )
        if not isinstance(customized, type(mark_model)):
            raise TypeError(f"{type(mark_model).__name__} customized into {type(customized).__name__}.")
        return customized

    @staticmethod
    def query_kinds(mark_model: RecognitionModel | None) -> frozenset[QueryKind]:
        """
        Query kinds a mark model adds.

        Parameters
        ----------
        mark_model : RecognitionModel | None
            Mark model of the preset; ``None`` when the model takes no object marks.

        Returns
        -------
        frozenset[QueryKind]
            Object marks with a mark model; nothing otherwise.
        """
        return frozenset() if mark_model is None else frozenset({QueryKind.MARK})
