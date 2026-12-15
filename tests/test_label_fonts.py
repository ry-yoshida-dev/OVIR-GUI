import pytest
from PIL import Image, ImageFont

from ovir_gui.data_types import ImageSize
from ovir_gui.export import OverlayRenderer
from ovir_gui.export.label_fonts import LabelFonts
from ovir_gui.results import FrameResult, PixelBox, RecognitionTask, RecognizedInstance


class TestLabelFonts:
    """
    Labels are drawn with a font holding their characters.
    """

    @staticmethod
    def _drawn(class_name: str) -> bytes:
        result: FrameResult = FrameResult(
            task=RecognitionTask.DETECTION,
            image_size=ImageSize(200, 100),
            instances=(RecognizedInstance(class_name, class_name, 0.8, PixelBox(10.0, 40.0, 150.0, 90.0), None),),
        )
        renderer: OverlayRenderer = OverlayRenderer({class_name: "#ff0000"}, False)
        return renderer.render(Image.new("RGB", (200, 100)), result).tobytes()

    def test_latin_labels_keep_the_bundled_font(self) -> None:
        bundled: ImageFont.FreeTypeFont | ImageFont.ImageFont = ImageFont.load_default(size=16)
        assert LabelFonts.font_for("person 0.87", 16).getmask("person").size == bundled.getmask("person").size

    def test_japanese_labels_are_told_apart(self) -> None:
        if not any(self._has_font(name) for name in LabelFonts.SYSTEM_FONT_NAMES[:8]):
            pytest.skip("no font with Japanese characters is installed")
        assert self._drawn("車") != self._drawn("犬")

    def test_label_no_font_holds_is_still_drawn(self) -> None:
        assert self._drawn("\U0010fffd")

    @staticmethod
    def _has_font(name: str) -> bool:
        try:
            _ = ImageFont.truetype(name, 16)
        except OSError:
            return False
        return True
