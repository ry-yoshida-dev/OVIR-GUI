import secrets
from collections.abc import Sequence

from ...data_types import JsonObject


class RevisedEntries:
    """
    Keyed entries of a list sent to browsers, numbered by the revision that last changed them.

    A browser that holds the list of a revision is sent only the entries changed since, as long as the keys are the same
    and in the same order; otherwise, or for a revision of another run of the server, it is sent every entry.
    """

    def __init__(self) -> None:
        self._epoch: str = secrets.token_hex(4)
        self._generation: int = 0
        self._keys: tuple[str, ...] | None = None
        self._keys_generation: int = 0
        self._entries: dict[str, tuple[JsonObject, int]] = {}

    def update(self, entries: Sequence[tuple[str, JsonObject]]) -> None:
        """
        Take the list as it is now.

        Parameters
        ----------
        entries : Sequence[tuple[str, JsonObject]]
            Key and document of each entry, in list order.
        """
        keys: tuple[str, ...] = tuple(key for key, _ in entries)
        changed: list[tuple[str, JsonObject]] = [
            (key, document)
            for key, document in entries
            if (held := self._entries.get(key)) is None or held[0] != document
        ]
        if changed or keys != self._keys:
            self._generation += 1
        if keys != self._keys:
            self._keys = keys
            self._keys_generation = self._generation
        kept: dict[str, tuple[JsonObject, int]] = {key: self._entries[key] for key in keys if key in self._entries}
        kept.update((key, (document, self._generation)) for key, document in changed)
        self._entries = {key: kept[key] for key in keys}

    @property
    def revision(self) -> str:
        """
        Revision of the list as last taken.

        Returns
        -------
        str
            Revision, unique to this run of the server.
        """
        return f"{self._epoch}.{self._generation}"

    def since(self, revision: str | None) -> tuple[str | None, list[JsonObject]]:
        """
        Entries a browser holding the list of a revision needs.

        Parameters
        ----------
        revision : str | None
            Revision of the list the browser holds.

        Returns
        -------
        tuple[str | None, list[JsonObject]]
            The given revision with the entries changed since it, or ``None`` with every entry when the browser needs
            the whole list.
        """
        base: int | None = self._base_generation(revision)
        documents: list[JsonObject] = [
            document for document, generation in self._entries.values() if base is None or generation > base
        ]
        return (None if base is None else revision), documents

    def _base_generation(self, revision: str | None) -> int | None:
        epoch, _, generation = (revision or "").partition(".")
        if epoch != self._epoch or not generation.isdecimal():
            return None
        base: int = int(generation)
        return base if self._keys_generation <= base <= self._generation else None
