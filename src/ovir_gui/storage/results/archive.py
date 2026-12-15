import io
import json
import zipfile
from itertools import pairwise
from pathlib import Path
from typing import ClassVar

import numpy as np

from ...data_types import JsonValue, UInt8Array
from ...result_library import ResultLibrary
from ..files.atomic import AtomicFile
from ..files.zip_manifest import ZipManifest
from .manifest_reader import ResultsManifestReader
from .snapshot import ResultsSnapshot


class ResultsArchive:
    """
    Every stored result in one ZIP file: ``manifest.json`` and, with masks, ``masks.npz``.

    ``masks.npz`` holds ``bits`` (the packed bits of every mask, concatenated) and ``offsets`` (where each mask starts
    in ``bits``, with the total length last). Writing goes through a temporary file, so a failed write leaves the
    previous archive intact.
    """

    MANIFEST_NAME: ClassVar[str] = "manifest.json"
    MASKS_NAME: ClassVar[str] = "masks.npz"

    def __init__(self, path: Path) -> None:
        """
        Name the archive; the file is not opened.

        Parameters
        ----------
        path : Path
            Location of the archive.
        """
        self._path: Path = path

    @property
    def path(self) -> Path:
        """
        Location of the archive.

        Returns
        -------
        Path
            Path given at construction.
        """
        return self._path

    def read(self) -> ResultLibrary:
        """
        Read every stored result.

        Returns
        -------
        ResultLibrary
            Results of unchanged and unreachable media files.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not a valid results archive.
        """
        return ZipManifest(self._path, self.MANIFEST_NAME, "results archive").read_with(self._library_from)

    def _library_from(self, archive: zipfile.ZipFile, manifest: dict[str, JsonValue]) -> ResultLibrary:
        mask_bits: list[UInt8Array] = (
            self._read_masks(archive.read(self.MASKS_NAME)) if self.MASKS_NAME in archive.namelist() else []
        )
        return ResultsManifestReader(mask_bits).read(manifest)

    def write(self, snapshot: ResultsSnapshot) -> None:
        """
        Write a snapshot, replacing the file.

        Parameters
        ----------
        snapshot : ResultsSnapshot
            Results converted on the owning thread.

        Raises
        ------
        OSError
            If the file cannot be written.
        """
        with (
            AtomicFile(self._path).replacing() as partial_path,
            zipfile.ZipFile(partial_path, "w", compression=zipfile.ZIP_DEFLATED) as archive,
        ):
            archive.writestr(self.MANIFEST_NAME, json.dumps(snapshot.manifest, ensure_ascii=False))
            if snapshot.mask_bits:
                archive.writestr(
                    self.MASKS_NAME, self._masks_bytes(snapshot.mask_bits), compress_type=zipfile.ZIP_STORED
                )

    @staticmethod
    def _masks_bytes(mask_bits: tuple[UInt8Array, ...]) -> bytes:
        lengths: list[int] = [int(bits.shape[0]) for bits in mask_bits]
        offsets: np.ndarray = np.concatenate(([0], np.cumsum(lengths))).astype(np.int64)
        buffer: io.BytesIO = io.BytesIO()
        np.savez_compressed(buffer, bits=np.concatenate(mask_bits).astype(np.uint8), offsets=offsets)
        return buffer.getvalue()

    @staticmethod
    def _read_masks(content: bytes) -> list[UInt8Array]:
        with np.load(io.BytesIO(content), allow_pickle=False) as arrays:
            bits: UInt8Array = np.asarray(arrays["bits"], dtype=np.uint8)
            offsets: list[int] = [int(offset) for offset in np.asarray(arrays["offsets"]).tolist()]
        if not offsets or offsets[-1] != bits.shape[0]:
            raise ValueError("mask offsets do not match the mask bits.")
        return [bits[start:end] for start, end in pairwise(offsets)]
