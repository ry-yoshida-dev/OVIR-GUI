import hashlib
import json
import logging
import os
import time
from collections import deque
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from threading import Lock
from typing import ClassVar

from file_handler import AtomicFile, JsonFieldReader

from ...inference import ModelProfile
from ...media import FrameKey
from ...result_library import ResultCatalog, ResultLibrary, StoredResult
from ..files.unreadable_file_namer import UnreadableFileNamer
from .archive import ResultsArchive
from .captured_catalog import CapturedCatalog
from .manifest_reader import ResultsManifestReader
from .manifest_writer import ResultsManifestWriter
from .restored_media import RestoredMedia
from .restored_part import RestoredPart
from .saved_media import SavedMedia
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
    the folder does not account for. The parts of a media file are read once the file is opened, so neither the start
    nor the memory grows with the files closed earlier; until then writing leaves them as they are. Reading remembers
    what each part holds, so the first write after it writes only what changed since. A part that cannot be read is
    moved out of the folder, so it costs only its own pictures. One another program holds, such as a virus scanner, is
    tried again shortly and then left where it is, to be read when its media file is opened again. A new result that
    needs its name has it read once more and joined with the new one, or moved out of the folder if that fails too;
    ``take_late_media`` tells of both. A part deleted by someone else is taken as gone. Reads and writes run on any
    thread, one at a time.
    """

    INDEX_NAME: ClassVar[str] = "profiles.json"
    PART_SUFFIX: ClassVar[str] = ".ovirresults"
    FRAMES_PER_PART: ClassVar[int] = 256
    DIGEST_LENGTH: ClassVar[int] = 16
    RETRY_COUNT: ClassVar[int] = 3
    RETRY_SECONDS: ClassVar[float] = 0.2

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
        # Parts whose pictures the live results do not hold yet, by profile key and media digest, and what was read
        # of them since: they are left alone until a capture shows that the live results took their media file over.
        self._unread_parts: dict[tuple[str, str], set[Path]] = {}
        self._read_media: dict[tuple[str, Path], dict[Path, StoredPictures]] = {}
        # Those of the unread parts that could not be read when they were needed, though they may be whole.
        self._held_parts: set[Path] = set()
        # What writes read or moved out of those, until it is taken over by the live results.
        self._late_media: deque[RestoredMedia] = deque()
        # Filled without the lock, which a long write holds, and applied by whatever takes it next.
        self._forgotten_profiles: deque[str] = deque()
        self._forgotten_media: deque[Path] = deque()
        self._media_paths: dict[str, Path] = {}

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
    def is_index_missing(self) -> bool:
        """
        Whether the folder holds results without the index naming their profiles, e.g. after copying it in part.

        Returns
        -------
        bool
            True for a folder that cannot be loaded, whose results the next write would delete.
        """
        return not self.is_saved and any(path.name.endswith(self.PART_SUFFIX) for path in self._listed_paths())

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
            If the index or a part cannot be read.
        ValueError
            If the index is invalid; the message names the file.
        """
        library: ResultLibrary = self.load_profiles()
        with self._lock:
            restored: RestoredMedia = self._read_parts(
                [part_path for part_paths in self._unread_parts.values() for part_path in part_paths]
            )
            if self._held_parts:
                raise OSError(f"{min(self._held_parts).as_posix()} cannot be read")
        for profile, pictures in restored.pictures.items():
            catalog: ResultCatalog = library.catalog_of(profile)
            for frame_key, stored in pictures:
                catalog.restore(frame_key, stored)
        self._set_aside_parts = restored.set_aside_parts
        return library

    def load_profiles(self) -> ResultLibrary:
        """
        Read the index and list the parts, whose pictures ``read_media`` reads as their media files are opened.

        Returns
        -------
        ResultLibrary
            Every profile of the index in order, without results.

        Raises
        ------
        OSError
            If the index cannot be read.
        ValueError
            If the index is invalid; the message names the file.
        """
        with self._lock:
            library: ResultLibrary = self._read_index(ResultsManifestReader())
            self._written_profiles = library.profiles
            self._written_media = {}
            self._read_media = {}
            self._unread_parts = {}
            self._held_parts = set()
            self._stray_paths = set()
            profile_keys: frozenset[str] = frozenset(profile.key for profile in library.profiles)
            for path in self._listed_paths():
                if self._is_part_of(path, profile_keys):
                    self._unread_parts.setdefault(self._part_key_of(path), set()).add(path)
                elif path != Path(self.INDEX_NAME):
                    self._stray_paths.add(path)
            self._is_listed = True
        return library

    def read_media(self, paths: Iterable[Path]) -> RestoredMedia:
        """
        Read what every profile holds of media files the live results have not taken over yet; safe on any thread.

        The parts read stay accounted for even if their pictures are never added to the live results. Parts holding
        only results of changed media files are deleted by the next write.

        Parameters
        ----------
        paths : Iterable[Path]
            Media files being opened.

        Returns
        -------
        RestoredMedia
            Results of the unchanged and unreachable files, the damaged parts moved out of the folder, and the files
            whose results could not all be read.
        """
        with self._lock:
            self._apply_forgotten()
            media: dict[str, Path] = {self._digest_of(path): path for path in paths}
            restored: RestoredMedia = self._read_parts(
                [
                    part_path
                    for (_, digest), part_paths in self._unread_parts.items()
                    if digest in media
                    for part_path in part_paths
                ]
            )
            held_digests: set[str] = {self._part_key_of(part_path)[1] for part_path in self._held_parts}
            return replace(
                restored, unread_paths=frozenset(media[digest] for digest in held_digests if digest in media)
            )

    def take_late_media(self) -> tuple[RestoredMedia, ...]:
        """
        Hand over what writes read or moved out of the parts that could not be read before; safe on any thread.

        Returns
        -------
        tuple[RestoredMedia, ...]
            One entry per part, each handed over once.
        """
        late: list[RestoredMedia] = []
        while self._late_media:
            late.append(self._late_media.popleft())
        return tuple(late)

    def forget_profiles(self, profiles: Iterable[ModelProfile]) -> None:
        """
        Have the next write delete the parts of profiles that were not read; safe on any thread and never waits.

        Parameters
        ----------
        profiles : Iterable[ModelProfile]
            Profiles removed from the live results.
        """
        self._forgotten_profiles.extend(profile.key for profile in profiles)

    def forget_media(self, paths: Iterable[Path]) -> None:
        """
        Have the next write delete the parts of media files that were not read; safe on any thread and never waits.

        Parameters
        ----------
        paths : Iterable[Path]
            Media files removed from the live results.
        """
        self._forgotten_media.extend(paths)

    def saved_media(self) -> tuple[SavedMedia, ...]:
        """
        List the media files the folder holds results of, reading one part of each file not listed before.

        Nothing is locked meanwhile, so a part written or deleted at the same time may be left out.

        Returns
        -------
        tuple[SavedMedia, ...]
            Media files with the room their results take, sorted by path; damaged parts are left out.
        """
        profile_keys: frozenset[str] = frozenset(profile.key for profile in self._written_profiles or ())
        part_paths: dict[str, list[Path]] = {}
        byte_counts: dict[str, int] = {}
        for part_path in sorted(self._listed_paths()):
            if not self._is_part_of(part_path, profile_keys):
                continue
            try:
                byte_count: int = (self._directory / part_path).stat().st_size
            except FileNotFoundError:
                continue
            digest: str = self._part_key_of(part_path)[1]
            part_paths.setdefault(digest, []).append(part_path)
            byte_counts[digest] = byte_counts.get(digest, 0) + byte_count
        saved: list[SavedMedia] = []
        for digest, paths in part_paths.items():
            media_path: Path | None = self._media_path_of(digest, paths)
            if media_path is not None:
                saved.append(SavedMedia(media_path, byte_counts[digest]))
        return tuple(sorted(saved, key=lambda media: media.path))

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
            self._apply_forgotten()
            self._take_over(snapshot)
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
            kept_path: Path = self._directory.rename(UnreadableFileNamer.get_kept_path(self._directory))
            self._written_profiles = None
            self._written_media = {}
            self._stray_paths = set()
            self._unread_parts = {}
            self._held_parts = set()
            self._read_media = {}
            self._is_listed = False
        return kept_path

    def _move_out(self, part_paths: list[Path]) -> SetAsideParts | None:
        """Move parts out of the folder; ``None`` when none of them exists any more."""
        directory: Path = UnreadableFileNamer.get_kept_path(self._directory)
        moved_paths: list[Path] = []
        for part_path in part_paths:
            if not (self._directory / part_path).exists():
                continue
            (directory / part_path).parent.mkdir(parents=True, exist_ok=True)
            try:
                _ = (self._directory / part_path).replace(directory / part_path)
            except FileNotFoundError:
                continue
            moved_paths.append(part_path)
        return SetAsideParts(directory, tuple(moved_paths)) if moved_paths else None

    def _read_index(self, reader: ResultsManifestReader) -> ResultLibrary:
        index_path: Path = self._directory / self.INDEX_NAME
        text: bytes = self._read_retrying(index_path)
        try:
            return reader.read(JsonFieldReader.object_of(JsonFieldReader.parse(text.decode("utf-8")), "index"), [])
        except (ValueError, TypeError) as error:
            raise ValueError(f"{index_path.name} is not a valid results index: {error}") from error

    @classmethod
    def _read_retrying(cls, path: Path) -> bytes:
        for _ in range(cls.RETRY_COUNT - 1):
            try:
                return path.read_bytes()
            except FileNotFoundError:
                raise
            except OSError:
                time.sleep(cls.RETRY_SECONDS)
        return path.read_bytes()

    def _read_part(self, reader: ResultsManifestReader, part_path: Path, profile: ModelProfile) -> RestoredPart:
        try:
            return ResultsArchive(self._directory / part_path).read_with(
                lambda manifest, mask_bits: reader.read_part(manifest, mask_bits, profile)
            )
        except ValueError as error:
            raise ValueError(f"{part_path.as_posix()}: {error}") from error

    def _read_parts(self, part_paths: Collection[Path]) -> RestoredMedia:
        """
        Read parts, leaving those of changed media files for deletion.

        Damaged parts are moved out of the folder; those that cannot be opened are remembered as held and stay, unless
        they do not exist any more.
        """
        reader: ResultsManifestReader = ResultsManifestReader()
        profiles: dict[str, ModelProfile] = {profile.key: profile for profile in self._written_profiles or ()}
        pictures: dict[ModelProfile, list[tuple[FrameKey, StoredResult]]] = {}
        damaged_paths: list[Path] = []
        waiting_paths: list[Path] = sorted(part_paths)
        for attempt in range(self.RETRY_COUNT):
            if attempt and waiting_paths:
                time.sleep(self.RETRY_SECONDS)
            held_paths: list[Path] = []
            for part_path in waiting_paths:
                profile: ModelProfile = profiles[part_path.parent.name]
                try:
                    part: RestoredPart = self._read_part(reader, part_path, profile)
                except ValueError as error:
                    LOGGER.warning("Leaving out damaged results: %s", error)
                    damaged_paths.append(part_path)
                    continue
                except OSError as error:
                    LOGGER.warning("Results cannot be read for now: %s", error)
                    held_paths.append(part_path)
                    continue
                self._held_parts.discard(part_path)
                if not part.stored:
                    self._drop_unread(part_path)
                    self._stray_paths.add(part_path)
                    continue
                pictures.setdefault(profile, []).extend(part.stored)
                self._remember_part(profile.key, part_path, part)
            waiting_paths = held_paths
        for part_path in waiting_paths:
            if (self._directory / part_path).exists():
                self._held_parts.add(part_path)
            else:
                self._drop_unread(part_path)
        set_aside: SetAsideParts | None = self._set_aside_damaged(damaged_paths)
        return RestoredMedia({profile: tuple(stored) for profile, stored in pictures.items()}, set_aside)

    def _set_aside_damaged(self, damaged_paths: list[Path]) -> SetAsideParts | None:
        if not damaged_paths:
            return None
        try:
            set_aside: SetAsideParts | None = self._move_out(damaged_paths)
        except OSError as error:
            LOGGER.warning("Damaged results cannot be moved for now: %s", error)
            self._held_parts.update(path for path in damaged_paths if (self._directory / path).exists())
            return None
        for part_path in damaged_paths:
            self._drop_unread(part_path)
        return set_aside

    def _remember_part(self, profile_key: str, part_path: Path, part: RestoredPart) -> None:
        digests: dict[Path, str] = {frame_key.path: self._digest_of(frame_key.path) for frame_key, _ in part.stored}
        is_in_place: bool = part.is_complete and all(
            self._part_path_of(profile_key, digests[frame_key.path], frame_key) == part_path
            for frame_key, _ in part.stored
        )
        for path in digests:
            # A part that is not as this folder writes it is written again by the next write.
            self._read_media.setdefault((profile_key, path), {})[part_path] = part.stored if is_in_place else ()

    def _take_over(self, snapshot: ResultsSnapshot) -> None:
        """Account the parts of the media files the live results hold now to what was written of them."""
        for captured in snapshot.catalogs:
            for path in captured.media_revisions:
                media_key: tuple[str, Path] = (captured.profile.key, path)
                if not (self._unread_parts or self._read_media):
                    continue
                if media_key in self._written_media:
                    self._take_over_late(media_key, dict(captured.media.get(path, ())))
                    continue
                read_parts: dict[Path, StoredPictures] = self._read_media.pop(media_key, {})
                part_key: tuple[str, str] = (captured.profile.key, self._digest_of(path))
                unread_paths: set[Path] = self._unread_parts.pop(part_key, set[Path]()) - read_parts.keys()
                held_paths: set[Path] = unread_paths & self._held_parts
                if held_paths:
                    self._unread_parts[part_key] = held_paths
                self._stray_paths |= unread_paths - held_paths
                if read_parts:
                    self._written_media[media_key] = WrittenMedia(stored=(), parts=read_parts)
        profile_keys: frozenset[str] = frozenset(captured.profile.key for captured in snapshot.catalogs)
        self._forget_unread(lambda profile_key, digest: profile_key not in profile_keys)

    def _take_over_late(self, media_key: tuple[str, Path], live: Mapping[FrameKey, StoredResult]) -> None:
        """Account the parts that could be read only once their media file had new results, if they were added."""
        read_parts: dict[Path, StoredPictures] | None = self._read_media.get(media_key)
        if read_parts is None:
            return
        added: dict[Path, StoredPictures] = {
            part_path: ()
            for part_path, pictures in read_parts.items()
            if all(frame_key in live for frame_key, _ in pictures)
        }
        for part_path in added:
            del read_parts[part_path]
            self._drop_unread(part_path)
        if not read_parts:
            del self._read_media[media_key]
        if added:
            # Compared with nothing, the parts of the media file are written again where they changed.
            written: WrittenMedia = self._written_media[media_key]
            self._written_media[media_key] = WrittenMedia(stored=(), parts={**added, **written.parts})

    def _apply_forgotten(self) -> None:
        profile_keys: set[str] = set()
        while self._forgotten_profiles:
            profile_keys.add(self._forgotten_profiles.popleft())
        digests: set[str] = set()
        while self._forgotten_media:
            digests.add(self._digest_of(self._forgotten_media.popleft()))
        if profile_keys or digests:
            self._forget_unread(lambda profile_key, digest: profile_key in profile_keys or digest in digests)

    def _forget_unread(self, is_forgotten: Callable[[str, str], bool]) -> None:
        for part_key in [part_key for part_key in self._unread_parts if is_forgotten(*part_key)]:
            forgotten_paths: set[Path] = self._unread_parts.pop(part_key)
            self._held_parts -= forgotten_paths
            self._stray_paths |= forgotten_paths
        for profile_key, path in [
            (profile_key, path)
            for profile_key, path in self._read_media
            if is_forgotten(profile_key, self._digest_of(path))
        ]:
            del self._read_media[(profile_key, path)]

    def _drop_unread(self, part_path: Path) -> None:
        self._held_parts.discard(part_path)
        part_key: tuple[str, str] = self._part_key_of(part_path)
        part_paths: set[Path] | None = self._unread_parts.get(part_key)
        if part_paths is None:
            return
        part_paths.discard(part_path)
        if not part_paths:
            del self._unread_parts[part_key]

    def _media_path_of(self, digest: str, part_paths: Iterable[Path]) -> Path | None:
        """Media file of the parts sharing a digest, read from the first one that is not damaged and then kept."""
        if digest not in self._media_paths:
            for part_path in part_paths:
                try:
                    media_paths: tuple[Path, ...] = ResultsArchive(self._directory / part_path).read_manifest_with(
                        ResultsManifestReader.media_paths_of
                    )
                except (OSError, ValueError):
                    continue
                if media_paths:
                    self._media_paths[digest] = media_paths[0]
                    break
        return self._media_paths.get(digest)

    def _is_part_of(self, path: Path, profile_keys: frozenset[str]) -> bool:
        return len(path.parts) == 2 and path.parts[0] in profile_keys and path.name.endswith(self.PART_SUFFIX)

    def _part_key_of(self, part_path: Path) -> tuple[str, str]:
        return part_path.parent.name, part_path.name.removesuffix(self.PART_SUFFIX).partition("-")[0]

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
                    if part_path in self._held_parts:
                        part_stored = self._joined_with_held(media_key, part_path, part_stored)
                        parts[part_path] = part_stored
                    manifest, mask_bits = ResultsManifestWriter().convert(part_stored)
                    ResultsArchive(self._directory / part_path).write(manifest, mask_bits)
            self._stray_paths.update(part_path for part_path in previous_parts if part_path not in parts)
            written: WrittenMedia = WrittenMedia(stored=stored, parts=parts)
            self._written_media[media_key] = written
            current[media_key] = written

    def _joined_with_held(self, media_key: tuple[str, Path], part_path: Path, stored: StoredPictures) -> StoredPictures:
        """
        Join new results with those of a part that could not be read before, making room for them in its place.

        The pictures only the part holds are kept, and the others take over what the user rejected in it.
        """
        restored: RestoredMedia = self._read_parts([part_path])
        if part_path in self._held_parts:
            self._late_media.append(RestoredMedia({}, None, replaced_parts=self._move_out([part_path])))
            self._drop_unread(part_path)
            return stored
        self._drop_unread(part_path)
        read_parts: dict[Path, StoredPictures] | None = self._read_media.get(media_key)
        if read_parts is not None:
            _ = read_parts.pop(part_path, None)
            if not read_parts:
                del self._read_media[media_key]
        self._late_media.append(restored)
        joined: dict[FrameKey, StoredResult] = {
            frame_key: earlier for pictures in restored.pictures.values() for frame_key, earlier in pictures
        }
        for frame_key, result in stored:
            earlier: StoredResult | None = joined.get(frame_key)
            joined[frame_key] = result if earlier is None else result.with_rejections_of(earlier)
        return tuple(sorted(joined.items(), key=lambda picture: picture[0].frame_index or 0))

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
