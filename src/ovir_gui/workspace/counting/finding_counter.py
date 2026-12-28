from collections.abc import Callable, Iterable
from pathlib import Path
from typing import ClassVar
from weakref import WeakKeyDictionary

from ...result_library import ResultCatalog, StoredResult
from ...review import ReviewFilter
from .file_cache import FileCache


class FindingCounter:
    """
    Counts findings over the results of each file of one profile.

    The count of a file is kept until its results change, and the count of a stored result as long as the result
    lives, so a video receiving more frames counts only the new ones. Many results left to count, as after another
    minimum, can be counted ahead on another thread.
    """

    PROMPT_COUNT_LIMIT: ClassVar[int] = 100

    def __init__(self, count: Callable[[ReviewFilter, StoredResult], int]) -> None:
        """
        Start without any count.

        Parameters
        ----------
        count : Callable[[ReviewFilter, StoredResult], int]
            Counts the findings of one stored result.
        """
        self._count: Callable[[ReviewFilter, StoredResult], int] = count
        self._files: FileCache[tuple[ResultCatalog, ReviewFilter], int, int] = FileCache()
        self._review_filter: ReviewFilter | None = None
        self._results: WeakKeyDictionary[StoredResult, int] = WeakKeyDictionary()

    def counter(self, catalog: ResultCatalog, review_filter: ReviewFilter) -> Callable[[Path], int]:
        """
        How many findings the results of files hold now.

        Parameters
        ----------
        catalog : ResultCatalog
            Results of the profile.
        review_filter : ReviewFilter
            Review the findings are counted with.

        Returns
        -------
        Callable[[Path], int]
            Count of one file over every picture recognized in it; usable until the results or the review change.
        """
        self._use(catalog, review_filter)

        def count_of(path: Path) -> int:
            return self._files.value_of(
                path,
                catalog.revision_of(path),
                lambda: sum(self._count_of_result(review_filter, stored) for stored in catalog.stored_in(path)),
            )

        return count_of

    def preparation(
        self, catalog: ResultCatalog, review_filter: ReviewFilter, paths: Iterable[Path]
    ) -> Callable[[], None] | None:
        """
        Gather the results of files that were not counted yet, to be counted before ``counter`` needs them.

        Parameters
        ----------
        catalog : ResultCatalog
            Results of the profile.
        review_filter : ReviewFilter
            Review the findings are counted with.
        paths : Iterable[Path]
            Files to count.

        Returns
        -------
        Callable[[], None] | None
            Counts them, on any thread; ``None`` when there are so few that ``counter`` counts them promptly.
        """
        self._use(catalog, review_filter)
        # Counts of an earlier review go to the mapping it left behind, even when they end after the review changed.
        counts: WeakKeyDictionary[StoredResult, int] = self._results
        uncounted: list[StoredResult] = [
            stored
            for path in paths
            if not self._files.is_kept(path, catalog.revision_of(path))
            for stored in catalog.stored_in(path)
            if stored not in counts
        ]
        if len(uncounted) <= self.PROMPT_COUNT_LIMIT:
            return None

        def count_all() -> None:
            for stored in uncounted:
                counts[stored] = self._count(review_filter, stored)

        return count_all

    def _use(self, catalog: ResultCatalog, review_filter: ReviewFilter) -> None:
        self._files.use((catalog, review_filter))
        if review_filter != self._review_filter:
            self._review_filter = review_filter
            self._results = WeakKeyDictionary()

    def _count_of_result(self, review_filter: ReviewFilter, stored: StoredResult) -> int:
        count: int | None = self._results.get(stored)
        if count is None:
            count = self._count(review_filter, stored)
            self._results[stored] = count
        return count
