import contextlib
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class OutputSnapshot:
    """
    Files and folders an output directory held before an export.

    A cancelled or failed export removes its own files with it.

    Attributes
    ----------
    directory : Path
        Output directory.
    file_times : dict[Path, int]
        Modification time in nanoseconds of every file found.
    directories : frozenset[Path]
        Every folder found, the output directory included when it existed.
    """

    directory: Path
    file_times: dict[Path, int]
    directories: frozenset[Path]

    @classmethod
    def of(cls, directory: Path) -> "OutputSnapshot":
        """
        Note what a directory holds now.

        Parameters
        ----------
        directory : Path
            Output directory, which need not exist yet.

        Returns
        -------
        OutputSnapshot
            Files and folders below the directory.
        """
        file_times: dict[Path, int] = {}
        directories: set[Path] = set()
        if directory.is_dir():
            directories.add(directory)
            for path in directory.rglob("*"):
                if path.is_dir():
                    directories.add(path)
                elif path.is_file():
                    file_times[path] = path.stat().st_mtime_ns
        return cls(directory=directory, file_times=file_times, directories=frozenset(directories))

    def remove_new_files(self, written_paths: Collection[Path]) -> tuple[int, int]:
        """
        Remove the files the export wrote that appeared since the snapshot, and the folders they leave empty.

        Files that were there before, and new files the export did not write, such as a download landing in the same
        folder meanwhile, are left as they are.

        Parameters
        ----------
        written_paths : Collection[Path]
            Files the export wrote or reserved.

        Returns
        -------
        tuple[int, int]
            Files removed, and files that were there before but have been written since.
        """
        if not self.directory.is_dir():
            return 0, 0
        written: frozenset[Path] = frozenset(written_paths)
        removed_count: int = 0
        replaced_count: int = 0
        new_directories: list[Path] = [] if self.directory in self.directories else [self.directory]
        for path in self.directory.rglob("*"):
            if path.is_dir():
                if path not in self.directories:
                    new_directories.append(path)
                continue
            earlier_time: int | None = self.file_times.get(path)
            if earlier_time is None and path in written:
                with contextlib.suppress(FileNotFoundError):
                    path.unlink()
                    removed_count += 1
            elif earlier_time is not None and path.stat().st_mtime_ns != earlier_time:
                replaced_count += 1
        for directory in sorted(new_directories, key=lambda path: len(path.parts), reverse=True):
            with contextlib.suppress(OSError):
                directory.rmdir()
        return removed_count, replaced_count
