import unicodedata
from functools import cache
from typing import ClassVar

from PIL import Image, ImageDraw, ImageFont


class LabelFonts:
    """
    Fonts drawing labels in any language.

    The font bundled with Pillow holds basic Latin only; other text is drawn with the first font installed on macOS,
    Windows or Linux that holds all of its characters.
    """

    SYSTEM_FONT_NAMES: ClassVar[tuple[str, ...]] = (
        "ヒラギノ角ゴシック W3.ttc",
        "Arial Unicode.ttf",
        "AppleSDGothicNeo.ttc",
        "meiryo.ttc",
        "YuGothM.ttc",
        "msgothic.ttc",
        "msyh.ttc",
        "malgun.ttf",
        "segoeui.ttf",
        "NotoSansCJK-Regular.ttc",
        "NotoSansCJKjp-Regular.otf",
        "ipagp.ttf",
        "wqy-microhei.ttc",
        "NotoSans-Regular.ttf",
        "DejaVuSans.ttf",
    )
    MISSING_CHARACTER: ClassVar[str] = "\uffff"
    PROBE_SIZE: ClassVar[float] = 16.0

    @classmethod
    def font_for(cls, text: str, size: float) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        """
        Font to draw a label with.

        Parameters
        ----------
        text : str
            Label.
        size : float
            Font size in pixels.

        Returns
        -------
        ImageFont.FreeTypeFont | ImageFont.ImageFont
            The bundled font when it holds every character of ``text``, else the installed font holding the most.
        """
        return cls._opened(cls._name_for(frozenset(text)), size) or ImageFont.load_default(size=size)

    @classmethod
    @cache
    def _name_for(cls, characters: frozenset[str]) -> str | None:
        visible: list[str] = [character for character in characters if character.isprintable() and character != " "]
        best_name: str | None = None
        fewest_missing: int = len(visible) + 1
        for name in (None, *cls.SYSTEM_FONT_NAMES):
            font: ImageFont.FreeTypeFont | ImageFont.ImageFont | None = cls._opened(name, cls.PROBE_SIZE)
            if font is None:
                continue
            placeholder: bytes = cls._drawn(font, cls.MISSING_CHARACTER)
            missing_count: int = sum(cls._drawn(font, character) == placeholder for character in visible)
            if missing_count < fewest_missing:
                best_name, fewest_missing = name, missing_count
            if missing_count == 0:
                break
        return best_name

    @staticmethod
    def _drawn(font: ImageFont.FreeTypeFont | ImageFont.ImageFont, character: str) -> bytes:
        left, top, right, bottom = font.getbbox(character)
        picture: Image.Image = Image.new("L", (max(1, int(right - left)), max(1, int(bottom - top))))
        ImageDraw.Draw(picture).text((-left, -top), character, fill=255, font=font)
        return picture.tobytes()

    @staticmethod
    @cache
    def _opened(name: str | None, size: float) -> ImageFont.FreeTypeFont | ImageFont.ImageFont | None:
        if name is None:
            return ImageFont.load_default(size=size)
        # File systems may store the name in either Unicode form.
        for form in ("NFC", "NFD"):
            try:
                return ImageFont.truetype(unicodedata.normalize(form, name), size)
            except OSError:
                continue
        return None
