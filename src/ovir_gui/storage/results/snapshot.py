from dataclasses import dataclass
from functools import cached_property

from ...data_types import JsonValue, UInt8Array
from ...inference import ModelProfile
from ...media import FrameKey
from ...result_library import ResultCatalog, ResultLibrary, StoredResult
from .manifest_writer import ResultsManifestWriter


@dataclass(frozen=True, eq=False)
class ResultsSnapshot:
    """
    Every stored result captured for writing, detached from the live results so it can be written on another thread.

    Capturing only collects the stored results, which are never changed in place, so it is quick on the thread owning
    the results however many there are; the conversion into the manifest and the mask bits runs when either is first
    read, on the thread writing the snapshot.

    Attributes
    ----------
    profiles : tuple[tuple[ModelProfile, tuple[tuple[FrameKey, StoredResult], ...]], ...]
        Every profile with its pictures and their results, in order.
    """

    profiles: tuple[tuple[ModelProfile, tuple[tuple[FrameKey, StoredResult], ...]], ...]

    @classmethod
    def captured(cls, library: ResultLibrary) -> "ResultsSnapshot":
        """
        Capture the results as they are now; call on the thread owning them.

        Parameters
        ----------
        library : ResultLibrary
            Results of every profile.

        Returns
        -------
        ResultsSnapshot
            Captured results.
        """
        profiles: list[tuple[ModelProfile, tuple[tuple[FrameKey, StoredResult], ...]]] = []
        for profile in library.profiles:
            catalog: ResultCatalog = library.catalog_of(profile)
            stored: list[tuple[FrameKey, StoredResult]] = []
            for frame_key in catalog.frame_keys:
                result: StoredResult | None = catalog.stored_of(frame_key)
                if result is not None:
                    stored.append((frame_key, result))
            profiles.append((profile, tuple(stored)))
        return cls(tuple(profiles))

    @property
    def manifest(self) -> dict[str, JsonValue]:
        """
        Profiles, media, pictures with their findings, rejections and prompt signatures.

        Returns
        -------
        dict[str, JsonValue]
            Manifest written as ``manifest.json``.
        """
        return self._converted[0]

    @property
    def mask_bits(self) -> tuple[UInt8Array, ...]:
        """
        Packed bits of every instance mask, indexed by the ``mask`` field of the instances.

        Returns
        -------
        tuple[UInt8Array, ...]
            Bits written as ``masks.npz``.
        """
        return self._converted[1]

    @cached_property
    def _converted(self) -> tuple[dict[str, JsonValue], tuple[UInt8Array, ...]]:
        return ResultsManifestWriter().convert(self.profiles)
