from typing import Protocol

from open_vocabulary_detector import Device, Precision


class EngineSettings(Protocol):
    """Part of the settings every model library shares: which checkpoint runs where and in which precision."""

    @property
    def weights_path(self) -> str:
        """Hub id or local path of the checkpoint."""
        ...

    @property
    def device(self) -> Device:
        """Device the model runs on."""
        ...

    @property
    def precision(self) -> Precision:
        """Floating-point type the model runs in."""
        ...
