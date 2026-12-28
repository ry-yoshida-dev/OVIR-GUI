from pathlib import Path

from ...inference import ModelProfile
from ...media import FrameKey
from ...result_library import ResultCatalog, ResultLibrary, StoredResult
from .captured_catalog import CapturedCatalog
from .snapshot import ResultsSnapshot


class ResultsCapturer:
    """
    Captures the results for writing on the thread owning them, taking again only what changed since the last capture.

    A catalog whose revision did not change is taken over whole, and in a changed catalog only the media files whose
    revision changed are collected again, so a capture during a long recognition costs about the pictures recognized
    since the previous one, not every stored picture.
    """

    def __init__(self) -> None:
        """Start capturing with nothing captured yet."""
        self._captured: dict[ModelProfile, tuple[ResultCatalog, CapturedCatalog]] = {}

    def capture(self, library: ResultLibrary) -> ResultsSnapshot:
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
        captured: dict[ModelProfile, tuple[ResultCatalog, CapturedCatalog]] = {}
        for profile in library.profiles:
            catalog: ResultCatalog = library.catalog_of(profile)
            previous: tuple[ResultCatalog, CapturedCatalog] | None = self._captured.get(profile)
            captured[profile] = (
                catalog,
                self._captured_catalog(
                    profile, catalog, None if previous is None or previous[0] is not catalog else previous[1]
                ),
            )
        self._captured = captured
        return ResultsSnapshot(tuple(catalog for _, catalog in captured.values()))

    @staticmethod
    def _captured_catalog(
        profile: ModelProfile, catalog: ResultCatalog, previous: CapturedCatalog | None
    ) -> CapturedCatalog:
        if previous is not None and previous.revision == catalog.revision:
            return (
                previous
                if previous.profile is profile
                else CapturedCatalog(profile, previous.revision, previous.media_revisions, previous.media)
            )
        revisions: dict[Path, int] = catalog.media_revisions()
        media: dict[Path, tuple[tuple[FrameKey, StoredResult], ...]] = {}
        for path, revision in revisions.items():
            if previous is not None and previous.media_revisions.get(path) == revision:
                if path in previous.media:
                    media[path] = previous.media[path]
                continue
            keys: tuple[FrameKey, ...] = catalog.keys_of(path)
            stored: list[tuple[FrameKey, StoredResult]] = []
            for frame_key in keys:
                result: StoredResult | None = catalog.stored_of(frame_key)
                if result is not None:
                    stored.append((frame_key, result))
            if stored:
                media[path] = tuple(stored)
        return CapturedCatalog(profile, catalog.revision, revisions, media)
