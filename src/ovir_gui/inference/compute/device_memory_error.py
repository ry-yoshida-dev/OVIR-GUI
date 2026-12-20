from typing import ClassVar

import torch


class DeviceMemoryError(RuntimeError):
    """
    The GPU ran out of memory while recognizing pictures; fewer pictures at a time may still fit.

    PyTorch reports a full CUDA GPU with ``torch.cuda.OutOfMemoryError`` and a full Apple Silicon GPU with a plain
    ``RuntimeError`` naming the MPS backend, so ``describes`` tells both apart from other errors.
    """

    MESSAGE_PHRASES: ClassVar[tuple[str, ...]] = ("CUDA out of memory", "MPS backend out of memory")

    @classmethod
    def describes(cls, error: Exception) -> bool:
        """
        Whether an error raised by a model says that the GPU ran out of memory.

        Parameters
        ----------
        error : Exception
            Error raised while recognizing.

        Returns
        -------
        bool
            True for a CUDA out-of-memory error and for an error whose message says a GPU backend is out of memory.
        """
        if isinstance(error, torch.cuda.OutOfMemoryError):
            return True
        message: str = str(error)
        return any(phrase in message for phrase in cls.MESSAGE_PHRASES)
