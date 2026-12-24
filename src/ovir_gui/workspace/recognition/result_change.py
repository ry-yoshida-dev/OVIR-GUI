from dataclasses import dataclass

from ...prompting import PromptChange


@dataclass(frozen=True)
class ResultChange:
    """
    Why a stored result may no longer describe its picture.

    Attributes
    ----------
    prompt : PromptChange
        How the classes changed since the picture was recognized.
    is_file_changed : bool
        Whether the media file was replaced since, so the result belongs to another picture.
    """

    prompt: PromptChange
    is_file_changed: bool

    @property
    def is_unchanged(self) -> bool:
        """
        Whether the result is up to date.

        Returns
        -------
        bool
            True with the same file and the same classes.
        """
        return self.prompt.is_unchanged and not self.is_file_changed

    @property
    def description(self) -> str:
        """
        One line telling what changed.

        Returns
        -------
        str
            E.g. ``"The file changed after it was inferred"`` or ``"Inferred with other classes: added car"``; empty
            when unchanged.
        """
        if self.is_file_changed:
            return "The file changed after it was inferred"
        return "" if self.prompt.is_unchanged else f"Inferred with other classes: {self.prompt.description}"
