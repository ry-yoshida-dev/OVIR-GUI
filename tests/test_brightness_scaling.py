from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from ovir_gui.media import LoadedImage


class TestBrightnessScaling:
    """
    Grayscale pictures of more than 8 bits per pixel keep their shades, and 8-bit ones are left unchanged.
    """

    @pytest.mark.parametrize("suffix", [".png", ".tif"])
    def test_16_bit_picture_spans_black_to_white(self, tmp_path: Path, suffix: str) -> None:
        path: Path = tmp_path / f"deep{suffix}"
        Image.fromarray(np.array([[1000, 21000, 41000]], dtype=np.uint16)).save(path)
        assert self._shades_of(path) == [0, 128, 255]

    def test_floating_point_picture_is_scaled_leaving_missing_values_black(self, tmp_path: Path) -> None:
        path: Path = tmp_path / "heat.tif"
        Image.fromarray(np.array([[0.1, 0.5, 0.9, np.nan, np.inf]], dtype=np.float32)).save(path)
        assert self._shades_of(path) == [0, 128, 255, 0, 0]

    def test_32_bit_picture_with_negative_values_is_scaled(self, tmp_path: Path) -> None:
        path: Path = tmp_path / "depth.tif"
        Image.fromarray(np.array([[-100000, 0, 100000]], dtype=np.int32)).save(path)
        assert self._shades_of(path) == [0, 128, 255]

    def test_even_picture_is_black(self, tmp_path: Path) -> None:
        path: Path = tmp_path / "even.png"
        Image.fromarray(np.full((2, 2), 5000, dtype=np.uint16)).save(path)
        assert set(self._shades_of(path)) == {0}

    def test_picture_of_several_blocks_is_scaled_as_a_whole(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("ovir_gui.media.loading.brightness_scaling.BrightnessScaling.BLOCK_PIXEL_COUNT", 4)
        path: Path = tmp_path / "tall.png"
        Image.fromarray((np.arange(256, dtype=np.uint16) * 200).reshape(128, 2)).save(path)
        assert self._shades_of(path) == list(range(256))

    def test_8_bit_picture_is_unchanged(self, tmp_path: Path) -> None:
        path: Path = tmp_path / "plain.png"
        Image.fromarray(np.array([[40, 90]], dtype=np.uint8)).save(path)
        assert self._shades_of(path) == [40, 90]

    @staticmethod
    def _shades_of(path: Path) -> list[int]:
        pixels: np.ndarray = np.asarray(LoadedImage.open(path).image)
        assert pixels.ndim == 3
        assert (pixels == pixels[..., :1]).all()
        return [int(shade) for shade in pixels[..., 0].ravel()]
