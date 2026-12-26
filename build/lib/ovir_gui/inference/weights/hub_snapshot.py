from pathlib import Path
from typing import ClassVar

from pydantic import TypeAdapter, ValidationError


class HubSnapshot:
    """
    Files of one revision of a Hugging Face repository in the hub cache, telling whether a model loads from them alone.

    A download stopped halfway leaves some files, so the snapshot is complete only with the files every checkpoint of
    ``transformers`` is loaded from: the configuration, the processor with its tokenizer and every file of the weights.
    """

    CONFIG_NAME: ClassVar[str] = "config.json"
    PROCESSOR_NAMES: ClassVar[tuple[str, ...]] = ("processor_config.json", "preprocessor_config.json")
    TOKENIZER_CONFIG_NAME: ClassVar[str] = "tokenizer_config.json"
    TOKENIZER_NAMES: ClassVar[tuple[str, ...]] = ("tokenizer.json", "vocab.json", "vocab.txt")
    WEIGHTS_NAMES: ClassVar[tuple[str, ...]] = ("model.safetensors", "pytorch_model.bin")
    WEIGHTS_INDEX_SUFFIX: ClassVar[str] = ".index.json"
    SHARDS_KEY: ClassVar[str] = "weight_map"

    def __init__(self, directory: Path) -> None:
        """
        Read the files of one snapshot folder.

        Parameters
        ----------
        directory : Path
            Folder of the revision under ``snapshots``.
        """
        self._directory: Path = directory

    @property
    def is_complete(self) -> bool:
        """
        Whether a model loads without downloading another file.

        Returns
        -------
        bool
            True with the configuration, the processor, the tokenizer it names and every file of the weights.
        """
        return (
            self._is_stored(self.CONFIG_NAME)
            and any(self._is_stored(name) for name in self.PROCESSOR_NAMES)
            and (
                not self._is_stored(self.TOKENIZER_CONFIG_NAME)
                or any(self._is_stored(name) for name in self.TOKENIZER_NAMES)
            )
            and any(self._is_stored(name) or self._are_shards_stored(name) for name in self.WEIGHTS_NAMES)
        )

    def _is_stored(self, file_name: str) -> bool:
        return (self._directory / file_name).is_file()

    def _are_shards_stored(self, weights_name: str) -> bool:
        index_file: Path = self._directory / f"{weights_name}{self.WEIGHTS_INDEX_SUFFIX}"
        if not index_file.is_file():
            return False
        try:
            index: dict[str, object] = TypeAdapter(dict[str, object]).validate_json(index_file.read_bytes())
            shards: dict[str, str] = TypeAdapter(dict[str, str]).validate_python(index.get(self.SHARDS_KEY))
        except ValidationError:
            return False
        return bool(shards) and all(self._is_stored(name) for name in set(shards.values()))
