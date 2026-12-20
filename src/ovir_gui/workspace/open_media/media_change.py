from dataclasses import dataclass
from pathlib import Path

from ...media import FrameKey, MediaItem


@dataclass(frozen=True)
class MediaChange:
    """
    Files added to and removed from the open media at once, with the picture shown before and after.

    Each file keeps its position in the list, so undoing a close puts the files back where they were even when other
    files were opened meanwhile.

    Attributes
    ----------
    description : str
        What the change did, such as ``closing 3 files``.
    added : tuple[tuple[int, MediaItem], ...]
        Files added, each with its position in the list afterwards.
    removed : tuple[tuple[int, MediaItem], ...]
        Files removed, each with its position in the list before.
    shown_before : FrameKey | None
        Picture shown before the change.
    shown_after : FrameKey | None
        Picture shown after the change.
    """

    description: str
    added: tuple[tuple[int, MediaItem], ...]
    removed: tuple[tuple[int, MediaItem], ...]
    shown_before: FrameKey | None
    shown_after: FrameKey | None

    @property
    def paths(self) -> frozenset[Path]:
        """Files added or removed."""
        return frozenset(item.path for _, item in (*self.added, *self.removed))

    def reversed(self) -> "MediaChange":
        """
        Make the change that takes this one back.

        Returns
        -------
        MediaChange
            Change adding what this one removed and removing what it added.
        """
        return MediaChange(self.description, self.removed, self.added, self.shown_after, self.shown_before)

    def applied_to(self, items: list[MediaItem]) -> list[MediaItem]:
        """
        Make the open media after the change.

        Parameters
        ----------
        items : list[MediaItem]
            Open media in list order.

        Returns
        -------
        list[MediaItem]
            Open media without the removed files and with the added ones at their positions; a file already open is not
            added twice.
        """
        removed_paths: frozenset[Path] = frozenset(item.path for _, item in self.removed)
        result: list[MediaItem] = [item for item in items if item.path not in removed_paths]
        present: set[Path] = {item.path for item in result}
        for position, item in sorted(self.added, key=lambda entry: entry[0]):
            if item.path in present:
                continue
            result.insert(min(position, len(result)), item)
            present.add(item.path)
        return result
