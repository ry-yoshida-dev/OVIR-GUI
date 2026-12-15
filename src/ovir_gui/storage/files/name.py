from typing import ClassVar


class FileName:
    """Rules for names of files and directories that stay usable on macOS, Windows and Linux."""

    FORBIDDEN_CHARACTERS: ClassVar[frozenset[str]] = frozenset('/\\:*?"<>|')
    MAXIMUM_BYTE_COUNT: ClassVar[int] = 200
    FALLBACK: ClassVar[str] = "_"

    @classmethod
    def is_plain(cls, name: str) -> bool:
        """
        Whether a name can be used as it is, naming a visible file.

        Parameters
        ----------
        name : str
            Name without a suffix.

        Returns
        -------
        bool
            False for a blank name, a leading dot, a path separator, a character Windows forbids or a control character.
        """
        return bool(name.strip()) and not name.startswith(".") and all(cls._is_allowed(character) for character in name)

    @classmethod
    def cleaned(cls, text: str) -> str:
        """
        Usable name closest to a text, e.g. the directory of a class.

        Parameters
        ----------
        text : str
            Any text.

        Returns
        -------
        str
            The text with ``_`` for every forbidden character, without dots and spaces at its ends and shortened to
            ``MAXIMUM_BYTE_COUNT``; ``_`` when nothing is left.
        """
        allowed: str = "".join(character if cls._is_allowed(character) else "_" for character in text)
        return cls.shortened(allowed.strip(". ")).rstrip(". ") or cls.FALLBACK

    @classmethod
    def shortened(cls, name: str) -> str:
        """
        Beginning of a name leaving room for a suffix, as file systems limit names to 255 bytes.

        Parameters
        ----------
        name : str
            Name without a suffix.

        Returns
        -------
        str
            The name cut to ``MAXIMUM_BYTE_COUNT`` bytes of UTF-8 between two characters.
        """
        return name.encode()[: cls.MAXIMUM_BYTE_COUNT].decode(errors="ignore")

    @classmethod
    def _is_allowed(cls, character: str) -> bool:
        return character not in cls.FORBIDDEN_CHARACTERS and character.isprintable()
