from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass
from pathlib import Path

from ..wording import CountedNoun
from .kind import MediaKind


@dataclass(frozen=True)
class MediaCollection:
    """
    Image and video files found in user-given paths, split into new files and paths that add nothing.

    Attributes
    ----------
    media_paths : tuple[Path, ...]
        Resolved image and video files not known before, in the order given; directory contents are sorted by name.
    duplicate_count : int
        Files that were already known.
    unsupported_count : int
        Given paths that are neither directories nor supported files.
    unreadable_folder_count : int
        Given directories whose contents could not be listed, e.g. for lack of permission.
    unnameable_count : int
        Files left out because their path is not valid Unicode, so it can be neither shown nor saved.
    refused_count : int
        Files left out because they may not be opened, e.g. links to files outside the folders the browser may use.
    """

    media_paths: tuple[Path, ...]
    duplicate_count: int
    unsupported_count: int
    unreadable_folder_count: int = 0
    unnameable_count: int = 0
    refused_count: int = 0

    @classmethod
    def gather(
        cls,
        candidate_paths: Iterable[Path],
        known_paths: Collection[Path],
        is_permitted: Callable[[Path], bool] = lambda path: True,
    ) -> "MediaCollection":
        """
        Expand image and video files and those directly inside directories.

        Hidden files inside directories are skipped, and a directory that cannot be listed is counted and skipped.

        Parameters
        ----------
        candidate_paths : Iterable[Path]
            Files and directories chosen or dropped by the user.
        known_paths : Collection[Path]
            Resolved files that are already open.
        is_permitted : Callable[[Path], bool], optional
            Whether a file may be opened, given its path with every symbolic link followed; every file by default.

        Returns
        -------
        MediaCollection
            New files and counts of the ignored paths.
        """
        media_paths: list[Path] = []
        seen_paths: set[Path] = set(known_paths)
        duplicate_count: int = 0
        unsupported_count: int = 0
        unreadable_folder_count: int = 0
        unnameable_count: int = 0
        refused_count: int = 0
        for candidate_path in candidate_paths:
            found_paths: list[Path]
            if candidate_path.is_dir():
                try:
                    entries: list[Path] = list(candidate_path.iterdir())
                except OSError:
                    unreadable_folder_count += 1
                    continue
                found_paths = sorted(
                    entry for entry in entries if not entry.name.startswith(".") and MediaKind.is_supported(entry)
                )
            elif MediaKind.is_supported(candidate_path):
                found_paths = [candidate_path]
            else:
                unsupported_count += 1
                continue
            for found_path in found_paths:
                resolved_path: Path = found_path.resolve()
                if not is_permitted(resolved_path):
                    refused_count += 1
                    continue
                if not cls.is_nameable(resolved_path):
                    unnameable_count += 1
                    continue
                if resolved_path in seen_paths:
                    duplicate_count += 1
                    continue
                seen_paths.add(resolved_path)
                media_paths.append(resolved_path)
        return cls(
            media_paths=tuple(media_paths),
            duplicate_count=duplicate_count,
            unsupported_count=unsupported_count,
            unreadable_folder_count=unreadable_folder_count,
            unnameable_count=unnameable_count,
            refused_count=refused_count,
        )

    @property
    def left_out_count(self) -> int:
        """Files found but not opened for a reason the user should know."""
        return self.unnameable_count + self.refused_count

    @staticmethod
    def is_nameable(path: Path) -> bool:
        """
        Whether a path is valid Unicode, so that it can be sent to the browser and saved.

        File systems of Linux allow any bytes in names, e.g. those of files unpacked from an old Windows archive; Python
        keeps bytes that are not UTF-8 as lone surrogates, which no JSON document can hold.

        Parameters
        ----------
        path : Path
            Path as read from the file system.

        Returns
        -------
        bool
            False when the path holds a lone surrogate.
        """
        try:
            _ = str(path).encode("utf-8")
        except UnicodeEncodeError:
            return False
        return True

    def describe(self, headline: str) -> str:
        """
        Status message naming the paths that added nothing.

        Parameters
        ----------
        headline : str
            Leading sentence, e.g. ``"Added 3 files"``.

        Returns
        -------
        str
            ``headline`` followed by the counts of the paths that added nothing in parentheses, if any.
        """
        notes: list[str] = []
        if self.duplicate_count:
            notes.append(f"{self.duplicate_count} already open")
        if self.unsupported_count:
            notes.append(f"{self.unsupported_count} unsupported skipped")
        if self.unreadable_folder_count:
            notes.append(f"{CountedNoun('folder').format_count(self.unreadable_folder_count)} could not be read")
        if self.refused_count:
            links: str = CountedNoun("link").format_count(self.refused_count)
            notes.append(f"{links} leading outside the folders this server lets you use skipped")
        if self.unnameable_count:
            files: str = CountedNoun("file").format_count(self.unnameable_count)
            notes.append(f"{files} skipped, as the name is not valid UTF-8")
        return f"{headline} ({', '.join(notes)})." if notes else f"{headline}."
