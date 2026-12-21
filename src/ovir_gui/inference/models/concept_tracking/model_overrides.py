from dataclasses import dataclass, replace
from typing import Self

from ...presets.override_limits import OverrideLimits
from ...presets.selection import ModelSelection
from ..model_overrides import ModelOverrides


@dataclass(frozen=True)
class ConceptTrackingOverrides(ModelOverrides):
    """
    Values of a concept tracker preset changed in the model settings.

    Attributes
    ----------
    confidence_threshold : float | None
        Minimum confidence of a detection in ``[0, 1]``; ``None`` keeps the preset's.

    Raises
    ------
    ValueError
        If a threshold is outside ``[0, 1]``.
    """

    confidence_threshold: float | None = None

    def __post_init__(self) -> None:
        OverrideLimits.check_threshold("confidence_threshold", self.confidence_threshold)

    @classmethod
    def of_selection(cls, selection: ModelSelection) -> Self:
        """Take the confidence threshold."""
        return cls(
            confidence_threshold=selection.confidence_threshold,
        )

    def written_into(self, selection: ModelSelection) -> ModelSelection:
        """Write the confidence threshold."""
        return replace(
            selection,
            confidence_threshold=self.confidence_threshold,
        )
