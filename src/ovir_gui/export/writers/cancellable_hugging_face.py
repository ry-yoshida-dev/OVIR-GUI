import json
from pathlib import Path

from classification_format import AnnotationDataset, HuggingFaceWriter

from ..pictures.targets import ExportTargets
from ..progress import ExportProgress


class CancellableHuggingFaceWriter(HuggingFaceWriter):
    """``HuggingFaceWriter`` stopping between two pictures it copies once the export was cancelled."""

    def __init__(self, is_confidence_included: bool, targets: ExportTargets, progress: ExportProgress) -> None:
        """
        Write a dataset as a part of an export.

        Parameters
        ----------
        is_confidence_included : bool
            Whether the confidence of every class is written.
        targets : ExportTargets
            Writes every file, so an earlier one stays until the new one is complete.
        progress : ExportProgress
            Progress of the export, stopping it once cancelled.
        """
        super().__init__(is_confidence_included=is_confidence_included)
        self._targets: ExportTargets = targets
        self._progress: ExportProgress = progress

    def write(self, dataset: AnnotationDataset, output_directory: Path) -> tuple[Path, ...]:
        """
        Place the images and write the metadata file.

        Parameters
        ----------
        dataset : AnnotationDataset
            Dataset to export.
        output_directory : Path
            Directory receiving the images and the metadata file.

        Returns
        -------
        tuple[Path, ...]
            Placed images in image order followed by ``metadata.jsonl``.

        Raises
        ------
        ValueError
            If two images share a file name, or a placed image would replace a source image.
        FileNotFoundError
            If an image file does not exist.
        ExportCancelled
            If the export was cancelled meanwhile.
        """
        self._ensure_images_exist(dataset)
        metadata_path: Path = output_directory / self.metadata_file_name
        destinations: tuple[Path, ...] = tuple(output_directory / image.image_path.name for image in dataset.images)
        self._ensure_unique_paths((*destinations, metadata_path), "image and metadata files")
        self._ensure_sources_preserved(dataset, (*destinations, metadata_path))
        output_directory.mkdir(parents=True, exist_ok=True)
        lines: list[str] = []
        for image, destination in zip(dataset.images, destinations, strict=True):
            self._progress.check()
            with self._targets.writing(destination) as partial:
                self.image_transfer.apply(image.image_path, partial)
            lines.append(json.dumps(self.build_record(image, dataset), ensure_ascii=False) + "\n")
        with self._targets.writing(metadata_path) as partial:
            partial.write_text("".join(lines), encoding="utf-8", newline="\n")
        return (*destinations, metadata_path)
