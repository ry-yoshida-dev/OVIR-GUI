from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PreviewKey:
    """
    One encoded picture: which image or video frame, of which version of its file, and how large.

    Attributes
    ----------
    path : Path
        Image or video file.
    version : str
        Version of the file, changing whenever the file changes.
    frame_index : int | None
        Frame of a video; ``None`` for an image.
    max_side : int
        Longest side of the encoded picture.
    """

    path: Path
    version: str
    frame_index: int | None
    max_side: int

    @property
    def entity_tag(self) -> str:
        """
        ``ETag`` header value of the encoded picture.

        Returns
        -------
        str
            Quoted tag changing with the file, the frame and the size.
        """
        return f'"{self.version}-{"" if self.frame_index is None else self.frame_index}-{self.max_side}"'

    def is_held_by(self, if_none_match: str | None) -> bool:
        """
        Whether the browser already holds the encoded picture.

        Parameters
        ----------
        if_none_match : str | None
            ``If-None-Match`` header of the request, listing the tags the browser holds.

        Returns
        -------
        bool
            True when the tags name this picture, or any.
        """
        if if_none_match is None:
            return False
        held_tags: set[str] = {tag.strip().removeprefix("W/") for tag in if_none_match.split(",")}
        return "*" in held_tags or self.entity_tag in held_tags
