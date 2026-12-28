import os
from collections.abc import MutableMapping
from typing import ClassVar


class AppleGpuMemoryLimiter:
    """
    Caps the memory PyTorch's MPS backend may take on Apple Silicon, so a batch too large for the GPU fails fast.

    By default the backend may take 1.7 times the working set Metal recommends, more than the memory of most Macs, so a
    batch too large swaps out the whole system instead of raising the out-of-memory error that makes the recognition
    retry with fewer pictures at a time. The cap is the recommended working set, with the soft limit in the same
    proportion to it as PyTorch's defaults. The backend reads the limits once, when it first allocates, so they are set
    before any model is loaded; limits already set in the environment are kept.
    """

    HIGH_WATERMARK_VARIABLE: ClassVar[str] = "PYTORCH_MPS_HIGH_WATERMARK_RATIO"
    LOW_WATERMARK_VARIABLE: ClassVar[str] = "PYTORCH_MPS_LOW_WATERMARK_RATIO"
    HIGH_WATERMARK_RATIO: ClassVar[str] = "1.0"
    LOW_WATERMARK_RATIO: ClassVar[str] = "0.8"

    @classmethod
    def apply(cls, environment: MutableMapping[str, str] | None = None) -> None:
        """
        Set the limits unless the environment already sets either of them.

        Parameters
        ----------
        environment : MutableMapping[str, str] | None, optional
            Environment to write into; ``None`` writes into this process's environment.
        """
        variables: MutableMapping[str, str] = os.environ if environment is None else environment
        if cls.HIGH_WATERMARK_VARIABLE in variables or cls.LOW_WATERMARK_VARIABLE in variables:
            return
        variables[cls.HIGH_WATERMARK_VARIABLE] = cls.HIGH_WATERMARK_RATIO
        variables[cls.LOW_WATERMARK_VARIABLE] = cls.LOW_WATERMARK_RATIO
