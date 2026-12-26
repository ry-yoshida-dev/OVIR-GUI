from dataclasses import dataclass

from .captured_catalog import CapturedCatalog


@dataclass(frozen=True, eq=False)
class ResultsSnapshot:
    """
    Every stored result captured for writing, detached from the live results so it can be written on another thread.

    Attributes
    ----------
    catalogs : tuple[CapturedCatalog, ...]
        Results of every profile, in order.
    """

    catalogs: tuple[CapturedCatalog, ...]
