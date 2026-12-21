from dataclasses import dataclass, replace
from typing import Self

from ...presets.override_limits import OverrideLimits
from ...presets.selection import ModelSelection
from ..model_overrides import ModelOverrides


@dataclass(frozen=True)
class ObjectTrackingOverrides(ModelOverrides):
    """
    Values of an object tracker preset changed in the model settings.

    Attributes
    ----------
    minimum_presence : float | None
        Minimum presence of a shown object in ``[0, 1]``, saved as the confidence threshold; ``None`` keeps the
        preset's.

    Raises
    ------
    ValueError
        If a threshold is outside ``[0, 1]``.
    """

    minimum_presence: float | None = None

    def __post_init__(self) -> None:
        OverrideLimits.check_threshold("minimum_presence", self.minimum_presence)

    @classmethod
    def of_selection(cls, selection: ModelSelection) -> Self:
        """Take the minimum presence from the confidence threshold."""
        return cls(
            minimum_presence=selection.confidence_threshold,
        )

    def written_into(self, selection: ModelSelection) -> ModelSelection:
        """Write the minimum presence as the confidence threshold."""
        return replace(
            selection,
            confidence_threshold=self.minimum_presence,
        )
