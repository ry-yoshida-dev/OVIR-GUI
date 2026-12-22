import random

import numpy as np
import pytest

from ovir_gui.data_types import Float64Array
from ovir_gui.results import PixelBox, PixelBoxes


def random_box_of(rng: random.Random) -> PixelBox:
    left: float = rng.choice((0.0, rng.uniform(0.0, 50.0)))
    top: float = rng.uniform(0.0, 50.0)
    return PixelBox(left, top, left + rng.choice((0.0, rng.uniform(0.0, 30.0))), top + rng.uniform(0.0, 30.0))


class TestPixelBoxes:
    """
    The overlap of every pair of boxes equals the overlap of the two boxes alone, exactly.
    """

    def test_overlaps_equal_those_of_single_boxes(self) -> None:
        rng: random.Random = random.Random(11)
        first: list[PixelBox] = [random_box_of(rng) for _ in range(60)]
        second: list[PixelBox] = [random_box_of(rng) for _ in range(45)]
        overlaps: Float64Array = PixelBoxes.of(first).intersection_over_union(PixelBoxes.of(second))
        assert overlaps.tolist() == [[one.intersection_over_union(other) for other in second] for one in first]

    def test_no_boxes(self) -> None:
        boxes: PixelBoxes = PixelBoxes.of([PixelBox(0.0, 0.0, 1.0, 1.0)])
        assert len(PixelBoxes.of([])) == 0
        assert boxes.intersection_over_union(PixelBoxes.of([])).shape == (1, 0)

    def test_shape_is_checked(self) -> None:
        with pytest.raises(ValueError, match="shape"):
            _ = PixelBoxes(np.zeros((2, 3)))
