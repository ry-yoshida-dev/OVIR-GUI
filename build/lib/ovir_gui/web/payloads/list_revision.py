import secrets


class ListRevision:
    """
    Revision of a list sent to browsers, telling which revision a browser holding an earlier one can follow from.

    Each change of the list counts one generation up. A change of its shape, such as other keys, also marks the
    generation from which a browser holding an earlier revision must be sent the whole list. A revision of another run
    of the server is never followed from.
    """

    def __init__(self) -> None:
        self._epoch: str = secrets.token_hex(4)
        self._generation: int = 0
        self._shape_generation: int = 0

    @property
    def generation(self) -> int:
        """
        Generation of the list as last changed.

        Returns
        -------
        int
            Count of the changes so far.
        """
        return self._generation

    @property
    def text(self) -> str:
        """
        Revision of the list as last changed, as sent to browsers.

        Returns
        -------
        str
            Revision, unique to this run of the server.
        """
        return f"{self._epoch}.{self._generation}"

    def advance(self, is_changed: bool, is_reshaped: bool) -> None:
        """
        Count a change of the list, if there is one.

        Parameters
        ----------
        is_changed : bool
            Whether an entry changed.
        is_reshaped : bool
            Whether the shape of the list changed, so a browser holding an earlier revision needs the whole list.
        """
        if is_changed or is_reshaped:
            self._generation += 1
        if is_reshaped:
            self._shape_generation = self._generation

    def base_generation(self, revision: str | None) -> int | None:
        """
        Find the generation whose later changes a browser holding the list of a revision needs.

        Parameters
        ----------
        revision : str | None
            Revision of the list the browser holds.

        Returns
        -------
        int | None
            Generation of that revision; ``None`` when the browser needs the whole list.
        """
        epoch, _, generation = (revision or "").partition(".")
        if epoch != self._epoch or not generation.isdecimal():
            return None
        base: int = int(generation)
        return base if self._shape_generation <= base <= self._generation else None
