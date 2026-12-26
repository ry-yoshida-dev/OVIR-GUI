from typing import Protocol


class Step(Protocol):
    """A change that can be undone, with a description of what it did."""

    @property
    def description(self) -> str:
        """What the change did, such as ``closing 3 files``, completing ``Undo …`` and ``Redo …``."""
        ...
