from dataclasses import dataclass, replace
from typing import Self

from open_vocabulary_classification import PromptAggregation

from ...presets.selection import ModelSelection
from ..model_overrides import ModelOverrides


@dataclass(frozen=True)
class ClassificationOverrides(ModelOverrides):
    """
    Values of a classifier preset changed in the model settings.

    Attributes
    ----------
    image_pooling : str | None
        Pooling of the image embedding; ``None`` keeps the preset's.
    tiling_grid_sizes : tuple[int, ...]
        Grids every picture is also scored on, each by its tiles along a side in increasing order, so that objects of
        different sizes each fill a tile of one grid; ``()`` scores the whole picture only.
    text_templates : tuple[str, ...] | None
        Sentences with one ``{}`` every phrase is filled into; ``("{}",)`` uses the phrase as it is and ``None`` keeps
        the templates of the preset.
    aggregation : PromptAggregation | None
        How the prompts and templates of every class become its score; ``None`` keeps the preset's.
    batch_size : int | None
        Pictures per forward pass, a power of two; ``None`` keeps the preset's.

    Raises
    ------
    ValueError
        If a tiling grid is smaller than 2, the grids are not increasing, no text template is given or the batch size
        is not a positive power of two.
    """

    image_pooling: str | None = None
    tiling_grid_sizes: tuple[int, ...] = ()
    text_templates: tuple[str, ...] | None = None
    aggregation: PromptAggregation | None = None
    batch_size: int | None = None

    def __post_init__(self) -> None:
        if any(size < 2 for size in self.tiling_grid_sizes):
            raise ValueError(f"tiling_grid_sizes must be at least 2. got {self.tiling_grid_sizes}")
        if list(self.tiling_grid_sizes) != sorted(set(self.tiling_grid_sizes)):
            raise ValueError(f"tiling_grid_sizes must be increasing. got {self.tiling_grid_sizes}")
        if self.text_templates is not None and not self.text_templates:
            raise ValueError("text_templates must hold at least one template; use ('{}',) for the phrase as it is.")
        self.check_batch_size(self.batch_size)

    @classmethod
    def of_selection(cls, selection: ModelSelection) -> Self:
        """Take the pooling, tiling, text templates, aggregation and batch size."""
        return cls(
            image_pooling=selection.image_pooling,
            tiling_grid_sizes=selection.tiling_grid_sizes,
            text_templates=selection.text_templates,
            aggregation=selection.aggregation,
            batch_size=selection.batch_size,
        )

    def written_into(self, selection: ModelSelection) -> ModelSelection:
        """Write the pooling, tiling, text templates, aggregation and batch size."""
        return replace(
            selection,
            image_pooling=self.image_pooling,
            tiling_grid_sizes=self.tiling_grid_sizes,
            text_templates=self.text_templates,
            aggregation=self.aggregation,
            batch_size=self.batch_size,
        )

    def with_batch_size(self, batch_size: int | None) -> Self:
        """Change the batch size."""
        return replace(self, batch_size=batch_size)

    def carried_over(self, previous: ModelOverrides) -> Self:
        """Keep the aggregation of a previous classifier, as its steps on similarities score every stored result."""
        if not isinstance(previous, ClassificationOverrides):
            return self
        return replace(self, aggregation=previous.aggregation)
