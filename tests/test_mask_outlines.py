import cv2
import numpy as np
import pytest

from ovir_gui.data_types import BoolArray, UInt8Array
from ovir_gui.results import InstanceMask

MARGIN = 5


class TestMaskOutlines:
    """
    Outlines run along the outer edges of the pixels of a mask, so they enclose its box and thin objects have one.
    """

    @staticmethod
    def _outlines(shape: BoolArray) -> list[list[tuple[float, float]]]:
        mask: InstanceMask | None = InstanceMask.from_dense(np.pad(shape, MARGIN))
        assert mask is not None
        return mask.polygons()

    @pytest.mark.parametrize(("width", "height"), [(10, 6), (1, 1), (1, 9), (9, 1), (2, 2)])
    def test_rectangle_reaches_its_outer_edges(self, width: int, height: int) -> None:
        [outline] = self._outlines(np.ones((height, width), dtype=np.bool_))
        right: int = MARGIN + width
        bottom: int = MARGIN + height
        assert sorted(outline) == [(MARGIN, MARGIN), (MARGIN, bottom), (right, MARGIN), (right, bottom)]

    def test_diagonal_line_has_an_outline(self) -> None:
        [outline] = self._outlines(np.eye(9, dtype=np.bool_))
        assert min(outline) == (MARGIN, MARGIN)
        assert max(outline) == (MARGIN + 9, MARGIN + 9)

    def test_regions_are_listed_from_the_largest(self) -> None:
        shape: BoolArray = np.zeros((12, 30), dtype=np.bool_)
        shape[:3, :3] = True
        shape[4:, 10:] = True
        outlines: list[list[tuple[float, float]]] = self._outlines(shape)
        assert [min(outline) for outline in outlines] == [(MARGIN + 10, MARGIN + 4), (MARGIN, MARGIN)]

    def test_round_object_keeps_its_area(self) -> None:
        circle: UInt8Array = np.zeros((101, 101), dtype=np.uint8)
        _ = cv2.circle(circle, (50, 50), 40, 1, -1)
        [outline] = self._outlines(circle.astype(np.bool_))
        area: float = cv2.contourArea(np.array(outline, dtype=np.float32))
        assert area == pytest.approx(int(circle.sum()), rel=0.02)
        assert len(outline) < 40
