from collections.abc import Callable
from pathlib import Path
from weakref import WeakKeyDictionary

from ...result_library import ResultCatalog, StoredResult
from ...review import ReviewFilter
from .file_cache import FileCache


class FindingTally:
    """
    Counts findings over the results of each file of one profile.

    The count of a file is kept until its results change, and the count of a stored result as long as the result
    lives, so a video receiving more frames counts only the new ones.
    """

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
        self._files.use((catalog, review_filter))
        if review_filter != self._review_filter:
            self._review_filter = review_filter
            self._results.clear()

        def count_of(path: Path) -> int:
            return self._files.value_of(
                path,
                catalog.revision_of(path),
                lambda: sum(self._count_of_result(review_filter, stored) for stored in catalog.stored_in(path)),
            )

        return count_of

    def _count_of_result(self, review_filter: ReviewFilter, stored: StoredResult) -> int:
        count: int | None = self._results.get(stored)
        if count is None:
            count = self._count(review_filter, stored)
            self._results[stored] = count
        return count
