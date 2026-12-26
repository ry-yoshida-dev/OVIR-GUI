import io
import json
import zipfile
from collections.abc import Callable, Sequence
from itertools import pairwise
from pathlib import Path
from typing import ClassVar

import numpy as np
from file_handler import AtomicFile

from ...data_types import JsonValue, UInt8Array
from ..files.zip_manifest import ZipManifest


class ResultsArchive:
    """
    ZIP file of results: ``manifest.json`` and, with masks, ``mask_bits.bin`` and ``mask_offsets.bin``.

    Each part of the results folder is one, and so was the single archive of every result written by earlier versions.
    ``mask_bits.bin`` holds the packed bits of every mask, concatenated, and ``mask_offsets.bin`` where each mask
    starts in them, with the total length last, as little-endian 64-bit integers. Archives of earlier versions held
    both in ``masks.npz`` as ``bits`` and ``offsets``. Writing goes through a temporary file, so a failed write leaves
    the previous archive intact.
    """

    MANIFEST_NAME: ClassVar[str] = "manifest.json"
    MASK_BITS_NAME: ClassVar[str] = "mask_bits.bin"
    MASK_OFFSETS_NAME: ClassVar[str] = "mask_offsets.bin"
    EARLIER_MASKS_NAME: ClassVar[str] = "masks.npz"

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

    def read_with[ContentT](self, reader: Callable[[dict[str, JsonValue], list[UInt8Array]], ContentT]) -> ContentT:
        """
        Read the manifest and the mask bits, and convert them while the file is open.

        Parameters
        ----------
        reader : Callable[[dict[str, JsonValue], list[UInt8Array]], ContentT]
            Converts the parsed manifest and the bits of every mask; a field of another type may raise ``TypeError``.

        Returns
        -------
        ContentT
            What ``reader`` returned.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not a valid results archive; the message names the file.
        """
        return ZipManifest(self._path, self.MANIFEST_NAME, "results archive").read_with(
            lambda archive, manifest: reader(manifest, self._mask_bits_of(archive))
        )

    def read_manifest_with[ContentT](self, reader: Callable[[dict[str, JsonValue]], ContentT]) -> ContentT:
        """
        Read the manifest alone, leaving the mask bits unread.

        Parameters
        ----------
        reader : Callable[[dict[str, JsonValue]], ContentT]
            Converts the parsed manifest; a field of another type may raise ``TypeError``.

        Returns
        -------
        ContentT
            What ``reader`` returned.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not a valid results archive; the message names the file.
        """
        return ZipManifest(self._path, self.MANIFEST_NAME, "results archive").read_with(
            lambda archive, manifest: reader(manifest)
        )

    def write(self, manifest: dict[str, JsonValue], mask_bits: Sequence[UInt8Array]) -> None:
        """
        Write a manifest and the mask bits it indexes, replacing the file.

        Parameters
        ----------
        manifest : dict[str, JsonValue]
            Content of ``manifest.json``.
        mask_bits : Sequence[UInt8Array]
            Packed bits of every mask; the mask entries are left out without any.

        Raises
        ------
        OSError
            If the file cannot be written.
        """
        with (
            AtomicFile(self._path).replacing() as partial_path,
            zipfile.ZipFile(partial_path, "w", compression=zipfile.ZIP_DEFLATED) as archive,
        ):
            archive.writestr(self.MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False))
            if mask_bits:
                lengths: list[int] = [int(bits.shape[0]) for bits in mask_bits]
                offsets: np.ndarray = np.concatenate(([0], np.cumsum(lengths))).astype("<i8")
                archive.writestr(self.MASK_BITS_NAME, np.concatenate(mask_bits).astype(np.uint8).tobytes())
                archive.writestr(self.MASK_OFFSETS_NAME, offsets.tobytes())

    def _mask_bits_of(self, archive: zipfile.ZipFile) -> list[UInt8Array]:
        names: list[str] = archive.namelist()
        if self.MASK_BITS_NAME in names:
            return self._split(
                np.frombuffer(archive.read(self.MASK_BITS_NAME), dtype=np.uint8),
                np.frombuffer(archive.read(self.MASK_OFFSETS_NAME), dtype="<i8").tolist(),
            )
        if self.EARLIER_MASKS_NAME in names:
            with np.load(io.BytesIO(archive.read(self.EARLIER_MASKS_NAME)), allow_pickle=False) as arrays:
                return self._split(np.asarray(arrays["bits"], dtype=np.uint8), np.asarray(arrays["offsets"]).tolist())
        return []

    @staticmethod
    def _split(bits: UInt8Array, offset_values: list[int]) -> list[UInt8Array]:
        offsets: list[int] = [int(offset) for offset in offset_values]
        if not offsets or offsets[-1] != bits.shape[0]:
            raise ValueError("mask offsets do not match the mask bits.")
        return [bits[start:end] for start, end in pairwise(offsets)]
