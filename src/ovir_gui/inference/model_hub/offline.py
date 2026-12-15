from collections.abc import Generator
from contextlib import contextmanager

from huggingface_hub import constants


@contextmanager
def hub_offline() -> Generator[None]:
    """
    Make ``huggingface_hub`` and ``transformers`` read only the files on this computer.

    Loading a cached model still asks the hub for files the repository does not have, and fails where the hub refuses
    the account, so such a model is loaded offline.

    Yields
    ------
    None
        While the hub is offline for the whole process.
    """
    was_offline: bool = constants.HF_HUB_OFFLINE
    constants.HF_HUB_OFFLINE = True
    try:
        yield
    finally:
        constants.HF_HUB_OFFLINE = was_offline
