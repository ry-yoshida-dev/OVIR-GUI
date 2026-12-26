from pathlib import Path

import pytest
from PIL import Image

from ovir_gui.media import LoadedImage


class TestTransparentPictures:
    """Pictures are read on white where they are transparent, whatever way the file tells it."""

    @pytest.mark.parametrize("suffix", [".png", ".webp", ".tif"])
    def test_black_shape_stands_out_on_white(self, tmp_path: Path, suffix: str) -> None:
        picture: Image.Image = Image.new("RGBA", (3, 1), (0, 0, 0, 0))
        picture.putpixel((1, 0), (0, 0, 0, 255))
        picture.putpixel((2, 0), (0, 0, 0, 128))
        path: Path = tmp_path / f"logo{suffix}"
        picture.save(path, lossless=True) if suffix == ".webp" else picture.save(path)
        assert self._pixels_of(path) == [(255, 255, 255), (0, 0, 0), (127, 127, 127)]

    def test_grayscale_with_transparency_is_read_on_white(self, tmp_path: Path) -> None:
        picture: Image.Image = Image.new("LA", (2, 1), (0, 0))
        picture.putpixel((1, 0), (40, 255))
        path: Path = tmp_path / "gray.png"
        picture.save(path)
        assert self._pixels_of(path) == [(255, 255, 255), (40, 40, 40)]

    @pytest.mark.parametrize("suffix", [".png", ".gif"])
    def test_transparent_palette_color_is_white(self, tmp_path: Path, suffix: str) -> None:
        picture: Image.Image = Image.new("P", (2, 1), 0)
        picture.putpalette([0, 0, 0, 200, 0, 0])
        picture.putpixel((1, 0), 1)
        path: Path = tmp_path / f"palette{suffix}"
        picture.save(path, transparency=0)
        assert self._pixels_of(path) == [(255, 255, 255), (200, 0, 0)]

    def test_opaque_picture_with_an_alpha_channel_is_unchanged(self, tmp_path: Path) -> None:
        picture: Image.Image = Image.new("RGBA", (2, 1), (10, 20, 30, 255))
        path: Path = tmp_path / "opaque.png"
        picture.save(path)
        assert self._pixels_of(path) == [(10, 20, 30)] * 2

    @staticmethod
    def _pixels_of(path: Path) -> list[tuple[int, ...]]:
        image: Image.Image = LoadedImage.open(path).image
        assert image.mode == "RGB"
        content: bytes = image.tobytes()
        return [tuple(content[start : start + 3]) for start in range(0, len(content), 3)]
