from typing import ClassVar, Protocol


class Step(Protocol):
    """A change that can be undone, with a description of what it did."""

    @property
    def description(self) -> str:
        """What the change did, such as ``closing 3 files``, completing ``Undo …`` and ``Redo …``."""
        ...


class StepHistory[S: Step]:
    """
    Changes of one owner, undone and redone one at a time.

    The owner is what the changes apply to, such as the open media of a task. Changes recorded for another owner start
    the history anew, and nothing is undone or redone for an owner the history does not belong to, so a change is never
    applied where it was not made.
    """

    STEP_LIMIT: ClassVar[int] = 50

    def __init__(self) -> None:
        self._owner: object = None
        self._done: list[S] = []
        self._undone: list[S] = []

    def record(self, owner: object, step: S) -> None:
        """
        Remember a change just made, and forget the changes undone before it.

        Parameters
        ----------
        owner : object
            What the change applies to; another owner than the last one starts the history anew.
        step : S
            Change made.
        """
        if owner is not self._owner:
            self.clear()
            self._owner = owner
        self._done.append(step)
        del self._done[: -self.STEP_LIMIT]
        self._undone.clear()

    def undo_description(self, owner: object) -> str | None:
        """
        Describe the change undone next.

        Parameters
        ----------
        owner : object
            What the change must apply to.

        Returns
        -------
        str | None
            Description of the last change of the owner; ``None`` when there is none.
        """
        return self._done[-1].description if self._done and owner is self._owner else None

    def redo_description(self, owner: object) -> str | None:
        """
        Describe the change redone next.

        Parameters
        ----------
        owner : object
            What the change must apply to.

        Returns
        -------
        str | None
            Description of the last undone change of the owner; ``None`` when there is none.
        """
        return self._undone[-1].description if self._undone and owner is self._owner else None

    def steps(self, owner: object) -> tuple[S, ...]:
        """
        Every change of an owner that can still be undone or redone.

        Parameters
        ----------
        owner : object
            What the changes must apply to.

        Returns
        -------
        tuple[S, ...]
            Changes to undo, oldest first, then those to redo; empty for another owner than the history's.
        """
        return (*self._done, *self._undone) if owner is self._owner else ()

    def take_undo(self, owner: object) -> S:
        """
        Take the last change to undo it, keeping it for redoing.

        Parameters
        ----------
        owner : object
            What the change must apply to.

        Returns
        -------
        S
            Change to undo.

        Raises
        ------
        IndexError
            If the owner has no change to undo.
        """
        if self.undo_description(owner) is None:
            raise IndexError("There is nothing to undo.")
        step: S = self._done.pop()
        self._undone.append(step)
        return step

    def take_redo(self, owner: object) -> S:
        """
        Take the last undone change to apply it again, keeping it for undoing.

        Parameters
        ----------
        owner : object
            What the change must apply to.

        Returns
        -------
        S
            Change to apply again.

        Raises
        ------
        IndexError
            If the owner has no undone change.
        """
        if self.redo_description(owner) is None:
            raise IndexError("There is nothing to redo.")
        step: S = self._undone.pop()
        self._done.append(step)
        return step

    def clear(self) -> None:
        """Forget every change."""
        self._owner = None
        self._done.clear()
        self._undone.clear()
