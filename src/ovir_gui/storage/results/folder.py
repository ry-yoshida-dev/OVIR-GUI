import hashlib
import json
import logging
import os
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import ClassVar

from file_handler import AtomicFile, JsonFields

from ...inference import ModelProfile
from ...media import FrameKey
from ...result_library import ResultCatalog, ResultLibrary, StoredResult
from .archive import ResultsArchive
from .captured_catalog import CapturedCatalog
from .manifest_reader import ResultsManifestReader
from .manifest_writer import ResultsManifestWriter
from .restored_part import RestoredPart
from .set_aside_parts import SetAsideParts
from .snapshot import ResultsSnapshot
from .written_media import WrittenMedia

LOGGER: logging.Logger = logging.getLogger(__name__)

type StoredPictures = tuple[tuple[FrameKey, StoredResult], ...]


class ResultsFolder:
    """
    Results kept in a folder: an index of the profiles and one part file per image or run of video frames.

    ``profiles.json`` lists the profiles in order; ``<profile key>/<media digest>.ovirresults`` holds the result of an
    image, and ``<profile key>/<media digest>-<run>.ovirresults`` the results of ``FRAMES_PER_PART`` consecutive frames
    of a video, the digest naming the media file. Each file is replaced atomically, so a failed write or a crash leaves
    every file whole; a crash during a write loses at most the changes of that write.

    Writing compares the captured pictures with those last written by identity, since stored results are never changed
    in place, and writes only the parts whose pictures changed, deleting those whose pictures are gone and any file
    the folder does not account for. Loading remembers what each part holds, so the first write after a start writes
    only what changed since. A part that cannot be read is moved out of the folder, so it costs only its own
    pictures and is neither read again nor deleted. Reads happen at start; writes run on any thread, one at a time.
    """

    INDEX_NAME: ClassVar[str] = "profiles.json"
    PART_SUFFIX: ClassVar[str] = ".ovirresults"
    FRAMES_PER_PART: ClassVar[int] = 256
    DIGEST_LENGTH: ClassVar[int] = 16
    UNREADABLE_TIME_FORMAT: ClassVar[str] = "%Y%m%d-%H%M%S"

    def __init__(self, directory: Path) -> None:
        """
        Name the folder; nothing is read or written yet.

        Parameters
        ----------
        directory : Path
            Folder holding the results, created by the first write.
        """
        self._directory: Path = directory
        self._lock: Lock = Lock()
        self._written_profiles: tuple[ModelProfile, ...] | None = None
        self._written_media: dict[tuple[str, Path], WrittenMedia] = {}
        self._stray_paths: set[Path] = set()
        self._is_listed: bool = False
        self._set_aside_parts: SetAsideParts | None = None

    @property
    def directory(self) -> Path:
        """
        Folder holding the results.

        Returns
        -------
        Path
            Path given at construction, whether or not it exists.
        """
        return self._directory

    @property
    def is_saved(self) -> bool:
        """
        Whether the folder holds saved results.

        Returns
        -------
        bool
            True once an index was written.
        """
        return (self._directory / self.INDEX_NAME).is_file()

    @property
    def set_aside_parts(self) -> SetAsideParts | None:
        """
        Damaged parts the last ``load`` left out.

        Returns
        -------
        SetAsideParts | None
            Where they are kept; ``None`` when every part was read.
        """
        return self._set_aside_parts

    def load(self) -> ResultLibrary:
        """
        Read every saved result and remember what each part holds, moving damaged parts out of the folder.

        Returns
        -------
        ResultLibrary
            Results of unchanged and unreachable media files, with every profile of the index in order.

        Raises
        ------
        OSError
            If the index cannot be read or a damaged part cannot be moved.
        ValueError
            If the index is invalid; the message names the file.
        """
        with self._lock:
            reader: ResultsManifestReader = ResultsManifestReader()
            library: ResultLibrary = self._read_index(reader)
            written: dict[tuple[str, Path], dict[Path, StoredPictures]] = {}
            accounted: set[Path] = {Path(self.INDEX_NAME)}
            damaged_paths: list[Path] = []
            for profile in library.profiles:
                catalog: ResultCatalog = library.catalog_of(profile)
                profile_directory: Path = self._directory / profile.key
                if not profile_directory.is_dir():
                    continue
                for part_file in sorted(profile_directory.glob(f"*{self.PART_SUFFIX}")):
                    part_path: Path = Path(profile.key) / part_file.name
                    try:
                        part: RestoredPart = self._read_part(reader, part_path, profile)
                    except (OSError, ValueError) as error:
                        LOGGER.warning("Leaving out damaged results: %s", error)
                        damaged_paths.append(part_path)
                        continue
                    for frame_key, stored in part.stored:
                        catalog.restore(frame_key, stored)
                    if self._remember_part(written, profile.key, part_path, part):
                        accounted.add(part_path)
            self._set_aside_parts = self._move_out(damaged_paths) if damaged_paths else None
            self._written_profiles = library.profiles
            self._written_media = {
                media_key: WrittenMedia(stored=(), parts=parts) for media_key, parts in written.items()
            }
            self._stray_paths = self._listed_paths() - accounted
            self._is_listed = True
        return library

    def write(self, snapshot: ResultsSnapshot) -> None:
        """
        Write what changed since the last write or load; safe on any thread.

        Parameters
        ----------
        snapshot : ResultsSnapshot
            Captured results.

        Raises
        ------
        OSError
            If a file cannot be written; what was written before stays accounted for, so the next write goes on from
            there.
        """
        with self._lock:
            if not self._is_listed:
                self._stray_paths |= self._listed_paths()
                self._is_listed = True
            current: dict[tuple[str, Path], WrittenMedia] = {}
            for captured in snapshot.catalogs:
                self._write_catalog(captured, current)
            profiles: tuple[ModelProfile, ...] = tuple(captured.profile for captured in snapshot.catalogs)
            if not self._is_same_profiles(profiles):
                AtomicFile(self._directory / self.INDEX_NAME).write_text(
                    json.dumps(ResultsManifestWriter.index_of(profiles), ensure_ascii=False)
                )
                self._written_profiles = profiles
            kept_paths: set[Path] = {part_path for media in current.values() for part_path in media.parts}
            obsolete_paths: set[Path] = self._stray_paths | {
                part_path for media in self._written_media.values() for part_path in media.parts
            }
            self._delete(obsolete_paths - kept_paths)
            self._written_media = current
            self._stray_paths = set()

    def set_aside(self) -> Path:
        """
        Rename a folder that could not be loaded, so the next write does not overwrite it.

        Returns
        -------
        Path
            New name of the folder, ``<name>.unreadable-<time>``.

        Raises
        ------
        OSError
            If the folder cannot be renamed.
        """
        with self._lock:
            kept_path: Path = self._directory.rename(self.unreadable_path_of(self._directory))
            self._written_profiles = None
            self._written_media = {}
            self._stray_paths = set()
            self._is_listed = False
        return kept_path

    @classmethod
    def unreadable_path_of(cls, path: Path) -> Path:
        """
        Name saved results that could not be loaded, keeping them beside their original name.

        Parameters
        ----------
        path : Path
            Folder or archive that could not be loaded.

        Returns
        -------
        Path
            ``<name>.unreadable-<time>`` in the same folder.
        """
        return path.with_name(f"{path.name}.unreadable-{datetime.now().strftime(cls.UNREADABLE_TIME_FORMAT)}")

    def _move_out(self, part_paths: list[Path]) -> SetAsideParts:
        directory: Path = self.unreadable_path_of(self._directory)
        for part_path in part_paths:
            (directory / part_path).parent.mkdir(parents=True, exist_ok=True)
            _ = (self._directory / part_path).replace(directory / part_path)
        return SetAsideParts(directory, tuple(part_paths))

    def _read_index(self, reader: ResultsManifestReader) -> ResultLibrary:
        index_path: Path = self._directory / self.INDEX_NAME
        text: bytes = index_path.read_bytes()
        try:
            return reader.read(JsonFields.object_of(JsonFields.parse(text.decode("utf-8")), "index"), [])
        except (ValueError, TypeError) as error:
            raise ValueError(f"{index_path.name} is not a valid results index: {error}") from error

    def _read_part(self, reader: ResultsManifestReader, part_path: Path, profile: ModelProfile) -> RestoredPart:
        try:
            return ResultsArchive(self._directory / part_path).read_with(
                lambda manifest, mask_bits: reader.read_part(manifest, mask_bits, profile)
            )
        except ValueError as error:
            raise ValueError(f"{part_path.as_posix()}: {error}") from error

    def _remember_part(
        self,
        written: dict[tuple[str, Path], dict[Path, StoredPictures]],
        profile_key: str,
        part_path: Path,
        part: RestoredPart,
    ) -> bool:
        if not part.stored:
            return False
        digests: dict[Path, str] = {frame_key.path: self._digest_of(frame_key.path) for frame_key, _ in part.stored}
        is_in_place: bool = part.is_complete and all(
            self._part_path_of(profile_key, digests[frame_key.path], frame_key) == part_path
            for frame_key, _ in part.stored
        )
        for path in digests:
            # A part that is not as this folder writes it is written again by the next write.
            written.setdefault((profile_key, path), {})[part_path] = part.stored if is_in_place else ()
        return True

    def _write_catalog(self, captured: CapturedCatalog, current: dict[tuple[str, Path], WrittenMedia]) -> None:
        profile_key: str = captured.profile.key
        for path, stored in captured.media.items():
            media_key: tuple[str, Path] = (profile_key, path)
            previous: WrittenMedia | None = self._written_media.get(media_key)
            if previous is not None and previous.stored is stored:
                current[media_key] = previous
                continue
            parts: dict[Path, StoredPictures] = self._parts_of(profile_key, path, stored)
            previous_parts: Mapping[Path, StoredPictures] = {} if previous is None else previous.parts
            for part_path, part_stored in parts.items():
                if not self._is_same_pictures(previous_parts.get(part_path), part_stored):
                    manifest, mask_bits = ResultsManifestWriter().convert(part_stored)
                    ResultsArchive(self._directory / part_path).write(manifest, mask_bits)
            self._stray_paths.update(part_path for part_path in previous_parts if part_path not in parts)
            written: WrittenMedia = WrittenMedia(stored=stored, parts=parts)
            self._written_media[media_key] = written
            current[media_key] = written

    def _parts_of(self, profile_key: str, path: Path, stored: StoredPictures) -> dict[Path, StoredPictures]:
        digest: str = self._digest_of(path)
        grouped: dict[Path, list[tuple[FrameKey, StoredResult]]] = {}
        for frame_key, result in stored:
            grouped.setdefault(self._part_path_of(profile_key, digest, frame_key), []).append((frame_key, result))
        return {part_path: tuple(pictures) for part_path, pictures in grouped.items()}

    def _digest_of(self, path: Path) -> str:
        return hashlib.sha256(os.fsencode(path)).hexdigest()[: self.DIGEST_LENGTH]

    def _part_path_of(self, profile_key: str, digest: str, frame_key: FrameKey) -> Path:
        if frame_key.frame_index is None:
            return Path(profile_key) / f"{digest}{self.PART_SUFFIX}"
        return Path(profile_key) / f"{digest}-{frame_key.frame_index // self.FRAMES_PER_PART}{self.PART_SUFFIX}"

    def _is_same_profiles(self, profiles: tuple[ModelProfile, ...]) -> bool:
        written: tuple[ModelProfile, ...] | None = self._written_profiles
        return (
            written is not None
            and len(written) == len(profiles)
            and all(old is new for old, new in zip(written, profiles, strict=True))
        )

    @staticmethod
    def _is_same_pictures(written: StoredPictures | None, stored: StoredPictures) -> bool:
        return (
            written is not None
            and len(written) == len(stored)
            and all(
                old_key == new_key and old is new
                for (old_key, old), (new_key, new) in zip(written, stored, strict=True)
            )
        )

    def _listed_paths(self) -> set[Path]:
        if not self._directory.is_dir():
            return set()
        return {path.relative_to(self._directory) for path in self._directory.rglob("*") if path.is_file()}

    def _delete(self, part_paths: set[Path]) -> None:
        for part_path in part_paths:
            (self._directory / part_path).unlink(missing_ok=True)
        for directory in {self._directory / part_path.parent for part_path in part_paths if part_path.parent.parts}:
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
