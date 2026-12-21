from dataclasses import dataclass, replace
from typing import Self

from ...presets.override_limits import OverrideLimits
from ...presets.selection import ModelSelection
from ..model_overrides import ModelOverrides


@dataclass(frozen=True)
class PromptableSegmentationOverrides(ModelOverrides):
    """
    Values of a promptable segmenter preset changed in the model settings.

    Attributes
    ----------
    batch_size : int | None
        Pictures per forward pass, a power of two; ``None`` keeps the preset's.

    Raises
    ------
    ValueError
        If the batch size is not a positive power of two.
    """

    batch_size: int | None = None

    def __post_init__(self) -> None:
        OverrideLimits.check_batch_size(self.batch_size)

    @classmethod
    def of_selection(cls, selection: ModelSelection) -> Self:
        """Take the batch size."""
        return cls(
            batch_size=selection.batch_size,
        )

    def written_into(self, selection: ModelSelection) -> ModelSelection:
        """Write the batch size."""
        return replace(
            selection,
            batch_size=self.batch_size,
        )

    def with_batch_size(self, batch_size: int | None) -> Self:
        """Change the batch size."""
        return replace(self, batch_size=batch_size)
