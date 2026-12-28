from typing import Protocol

from inference_engine import RuntimeSettings
from model_downloader import WeightsSettings


class EngineSettings(Protocol):
    """Part of the settings every model library shares: which checkpoint runs, and how it runs."""

    @property
    def weights(self) -> WeightsSettings:
        """Checkpoint to load, by its name in the library or its hub id."""
        ...

    @property
    def execution(self) -> RuntimeSettings:
        """Device, precision and batch size the model runs with."""
        ...
