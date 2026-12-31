import random

import numpy as np
import pytest

from ovir_gui.data_types import Float64Array, ImageSize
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
        overlaps: Float64Array = PixelBoxes.from_boxes(first).intersection_over_union(PixelBoxes.from_boxes(second))
        assert overlaps.tolist() == [[one.intersection_over_union(other) for other in second] for one in first]

    def test_no_boxes(self) -> None:
        boxes: PixelBoxes = PixelBoxes.from_boxes([PixelBox(0.0, 0.0, 1.0, 1.0)])
        assert len(PixelBoxes.from_boxes([])) == 0
        assert boxes.intersection_over_union(PixelBoxes.from_boxes([])).shape == (1, 0)

    def test_shape_is_checked(self) -> None:
        with pytest.raises(ValueError, match="shape"):
            _ = PixelBoxes(np.zeros((2, 3)))

    def test_box_is_clipped_to_the_picture(self) -> None:
        size: ImageSize = ImageSize(width=30, height=20)
        assert PixelBox(-4.5, 2.0, 12.0, 25.0).clipped_to(size) == PixelBox(0.0, 2.0, 12.0, 20.0)
        assert PixelBox(1.0, 2.0, 12.0, 13.0).clipped_to(size) == PixelBox(1.0, 2.0, 12.0, 13.0)
        assert PixelBox(31.0, 2.0, 40.0, 13.0).clipped_to(size).area == 0.0
