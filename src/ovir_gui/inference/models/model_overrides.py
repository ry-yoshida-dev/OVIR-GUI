from abc import ABC, abstractmethod
from typing import Self

from ..presets.selection import ModelSelection


class ModelOverrides(ABC):
    """
    Values of a preset the user changed in the model settings, typed by the kind of model reading them.

    Each kind of model has its own subclass holding only the values that model reads, next to its ``RecognitionModel``,
    so adding a kind of model adds its overrides there and nowhere else. The session file and the model settings panel
    keep every kind's values in one flat ``ModelSelection``; ``of_selection`` and ``written_into`` convert between the
    two, so that the flat form stays as it is.

    Attributes
    ----------
    batch_size : int | None
        Pictures per forward pass; ``None`` keeps the preset's, and always for models running one picture at a time.
    """

    batch_size: int | None = None

    @classmethod
    @abstractmethod
    def of_selection(cls, selection: ModelSelection) -> Self:
        """
        Take the values this kind of model reads from a flat selection.

        Parameters
        ----------
        selection : ModelSelection
            Selection as saved or sent, holding the values of every kind of model.

        Returns
        -------
        Self
            Overrides of this kind; the other values of the selection are left out.
        """

    @abstractmethod
    def written_into(self, selection: ModelSelection) -> ModelSelection:
        """
        Write these values into a flat selection.

        Parameters
        ----------
        selection : ModelSelection
            Selection of the preset whose values of every kind of model are empty.

        Returns
        -------
        ModelSelection
            ``selection`` holding these values in their flat fields.
        """

    def with_batch_size(self, batch_size: int | None) -> Self:
        """
        Change the pictures per forward pass.

        Parameters
        ----------
        batch_size : int | None
            Positive power of two, or ``None`` for the preset's.

        Returns
        -------
        Self
            Overrides with the batch size, or these overrides unchanged when the model runs one picture at a time.

        Raises
        ------
        ValueError
            If the batch size is not a positive power of two.
        """
        return self

    def carried_over(self, previous: "ModelOverrides") -> Self:
        """
        Keep what should stay when another preset of the same task replaces the one these overrides came from.

        Parameters
        ----------
        previous : ModelOverrides
            Overrides of the preset chosen before.

        Returns
        -------
        Self
            These overrides unless a subclass keeps some values of the previous ones.
        """
        return self

    @staticmethod
    def check_threshold(name: str, value: float | None) -> None:
        """
        Refuse a threshold outside ``[0, 1]``.

        Parameters
        ----------
        name : str
            Name of the threshold in the message.
        value : float | None
            Threshold, or ``None`` when not set.

        Raises
        ------
        ValueError
            If the threshold is outside ``[0, 1]``.
        """
        if value is not None and not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be in [0, 1]. got {value}")

    @staticmethod
    def check_batch_size(batch_size: int | None) -> None:
        """
        Refuse a batch size that is not a positive power of two.

        Parameters
        ----------
        batch_size : int | None
            Batch size, or ``None`` when not set.

        Raises
        ------
        ValueError
            If the batch size is not a positive power of two.
        """
        if batch_size is not None and (batch_size < 1 or batch_size & (batch_size - 1)):
            raise ValueError(f"batch_size must be a positive power of two. got {batch_size}")
