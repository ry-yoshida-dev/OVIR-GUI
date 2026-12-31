from functools import cache
from pathlib import Path

from huggingface_hub import try_to_load_from_cache
from image_encoding import EncoderBackend
from model_downloader import HubSnapshot, ModelCatalog, WeightsSettings
from open_vocabulary_detector import DetectorBackend
from open_vocabulary_segmentation import ObjectTrackerBackend, PromptableBackend

from ..licensing.dependency import LicensedDependency


class DeclaredWeights:
    """
    Weights the model libraries declare with the one hub revision and the files they load.

    The libraries name such weights by short names, e.g. ``"owlv2-base-patch16"``. The app names every checkpoint by
    its hub id, which saved results, benchmarks and the access to gated repositories refer to. Families of a licensed
    dependency are left out, since reading their declarations imports it; their weights go by their file names.
    """

    @classmethod
    def path_of(cls, weights: WeightsSettings) -> str:
        """
        Weights path of a checkpoint a library names.

        Parameters
        ----------
        weights : WeightsSettings
            Checkpoint of the settings of a library.

        Returns
        -------
        str
            Hub id of declared weights, otherwise the name as it is: a hub id or the file name of an Ultralytics
            checkpoint.
        """
        snapshot: HubSnapshot | None = cls._snapshots().get(weights.name)
        return weights.name if snapshot is None else snapshot.repository_id

    @classmethod
    def is_declared(cls, weights_path: str) -> bool:
        """
        Whether a library declares the revision and files of a checkpoint.

        Parameters
        ----------
        weights_path : str
            Weights path of the checkpoint.

        Returns
        -------
        bool
            False for weights loaded from the latest revision of their repository and for Ultralytics files.
        """
        return weights_path in cls._snapshots()

    @classmethod
    def is_stored(cls, weights_path: str, hub_cache_directory: Path) -> bool:
        """
        Whether every file of declared weights is in the hub cache, at the declared revision.

        Parameters
        ----------
        weights_path : str
            Weights path of declared weights.
        hub_cache_directory : Path
            Hugging Face hub cache.

        Returns
        -------
        bool
            False when a file is missing or only another revision was downloaded.

        Raises
        ------
        KeyError
            If no library declares the weights.
        """
        snapshot: HubSnapshot = cls._snapshots()[weights_path]
        return all(
            isinstance(
                try_to_load_from_cache(
                    snapshot.repository_id, file.path, cache_dir=hub_cache_directory, revision=snapshot.revision
                ),
                str,
            )
            for file in snapshot.files
        )

    @classmethod
    @cache
    def _snapshots(cls) -> dict[str, HubSnapshot]:
        """Every declared snapshot, by the name of its weights and by its hub id."""
        snapshots: dict[str, HubSnapshot] = {}
        for catalog in cls._catalogs():
            for weights in catalog:
                if isinstance(weights.files, HubSnapshot):
                    snapshots[weights.name] = weights.files
                    snapshots[weights.files.repository_id] = weights.files
        return snapshots

    @staticmethod
    def _catalogs() -> tuple[ModelCatalog, ...]:
        return (
            EncoderBackend.CLIP.checkpoint_loader.WEIGHTS,
            EncoderBackend.SIGLIP.checkpoint_loader.WEIGHTS,
            *(
                backend.checkpoint_loader.WEIGHTS
                for backend in DetectorBackend
                if LicensedDependency.of_detector_backend(backend) is None
            ),
            *(backend.catalog for backend in PromptableBackend),
            *(backend.catalog for backend in ObjectTrackerBackend),
        )
