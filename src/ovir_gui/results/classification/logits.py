from dataclasses import dataclass

import numpy as np

from ...data_types import Float64Array
from .logit_layout import LogitLayout


@dataclass(frozen=True, eq=False)
class ClassifierLogits:
    """
    Logit of every text vector a classifier compared one picture with.

    They are kept so the class scores can be computed with other aggregation steps on similarities without recognizing
    again.

    Attributes
    ----------
    layout : LogitLayout
        Text vectors the logits belong to, the same object for the pictures of a run.
    values : Float64Array
        Read-only copy of the logit of every vector of ``layout``, shape (E,).

    Raises
    ------
    ValueError
        If there is not one logit per vector.
    """

    layout: LogitLayout
    values: Float64Array

    def __post_init__(self) -> None:
        if self.values.shape != (len(self.layout.embeddings),):
            raise ValueError(f"values must have shape ({len(self.layout.embeddings)},). got {self.values.shape}")
        values: Float64Array = self.values.astype(np.float64, copy=True)
        values.setflags(write=False)
        object.__setattr__(self, "values", values)
