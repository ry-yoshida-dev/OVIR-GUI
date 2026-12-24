import uuid
from collections import OrderedDict
from collections.abc import Generator
from contextlib import contextmanager
from typing import ClassVar

from PIL import Image

from .draft import ReferenceDraft


class ReferenceDraftStore:
    """Reference images opened for boxing, kept until they are added to a class or pushed out by newer ones."""

    CAPACITY: ClassVar[int] = 16

    def __init__(self) -> None:
        self._drafts: OrderedDict[str, ReferenceDraft] = OrderedDict()

    def add(self, name: str, image: Image.Image) -> ReferenceDraft:
        """
        Keep a reference image for boxing.

        Parameters
        ----------
        name : str
            Display name of the image.
        image : Image.Image
            EXIF-upright RGB pixels.

        Returns
        -------
        ReferenceDraft
            Draft with a new identifier.
        """
        draft: ReferenceDraft = ReferenceDraft(draft_id=uuid.uuid4().hex, name=name, image=image)
        self._keep(draft)
        return draft

    def get(self, draft_id: str) -> ReferenceDraft:
        """
        Draft kept under an identifier.

        Parameters
        ----------
        draft_id : str
            Identifier of the draft.

        Returns
        -------
        ReferenceDraft
            Kept draft.

        Raises
        ------
        KeyError
            If no draft has the identifier any more.
        """
        if draft_id not in self._drafts:
            raise KeyError("The reference image is no longer open; add it again.")
        return self._drafts[draft_id]

    @contextmanager
    def used(self, draft_id: str) -> Generator[ReferenceDraft]:
        """
        Use a draft up, so that a request sent twice does not add its image twice.

        The draft is out of the store from the start, and is put back if the block fails.

        Parameters
        ----------
        draft_id : str
            Identifier of the draft.

        Yields
        ------
        ReferenceDraft
            Draft taken out of the store.

        Raises
        ------
        KeyError
            If no draft has the identifier any more.
        """
        draft: ReferenceDraft = self.get(draft_id)
        del self._drafts[draft_id]
        try:
            yield draft
        except BaseException:
            self._keep(draft)
            raise

    def _keep(self, draft: ReferenceDraft) -> None:
        self._drafts[draft.draft_id] = draft
        while len(self._drafts) > self.CAPACITY:
            self._drafts.popitem(last=False)
