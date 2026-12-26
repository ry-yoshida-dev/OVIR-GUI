from collections.abc import Callable
from pathlib import Path


class FileCache[ContextT, VersionT, ValueT]:
    """
    Values computed per file, kept until what they were computed from changes.

    The context is what every value depends on, such as the sampling or the classes; another context forgets every
    value. The version is what the value of one file depends on besides, such as the revision of its results.
    """

    def __init__(self) -> None:
        self._context: ContextT | None = None
        self._values: dict[Path, tuple[VersionT, ValueT]] = {}

    def use(self, context: ContextT) -> None:
        """
        Forget every value computed in another context; call before looking values up.

        Parameters
        ----------
        context : ContextT
            What every value depends on now.
        """
        if context != self._context:
            self._context = context
            self._values.clear()

    def is_kept(self, path: Path, version: VersionT) -> bool:
        """
        Whether the value of one file is kept, so that looking it up computes nothing.

        Parameters
        ----------
        path : Path
            File to look up.
        version : VersionT
            What the value of the file depends on besides the context.

        Returns
        -------
        bool
            True once the value was computed for this version in the context in use.
        """
        kept: tuple[VersionT, ValueT] | None = self._values.get(path)
        return kept is not None and kept[0] == version

    def value_of(self, path: Path, version: VersionT, compute: Callable[[], ValueT]) -> ValueT:
        """
        Value of one file, computed only when the file has none of this version.

        Parameters
        ----------
        path : Path
            File to look up.
        version : VersionT
            What the value of the file depends on besides the context.
        compute : Callable[[], ValueT]
            Computes the value.

        Returns
        -------
        ValueT
            The kept or the new value.
        """
        kept: tuple[VersionT, ValueT] | None = self._values.get(path)
        if kept is not None and kept[0] == version:
            return kept[1]
        value: ValueT = compute()
        self._values[path] = (version, value)
        return value
