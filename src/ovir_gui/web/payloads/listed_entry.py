from dataclasses import dataclass

from ...review import ReviewFilter
from .listed_picture import ListedPicture


@dataclass(frozen=True)
class ListedEntry:
    """
    Entry of a picture in the result table, with what it was built from and the generation that built it.

    Attributes
    ----------
    picture : ListedPicture
        Picture the entry describes.
    review_filter : ReviewFilter
        Criteria the entry was built with.
    document : bytes
        JSON of the entry as sent to browsers.
    generation : int
        Generation of the table that built the entry.
    """

    picture: ListedPicture
    review_filter: ReviewFilter
    document: bytes
    generation: int
