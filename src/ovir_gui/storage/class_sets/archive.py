import io
import json
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

from file_handler import AtomicFile, JsonFieldReader
from PIL import Image

from ...data_types import JsonValue
from ...prompting import ReferenceBox, ReferenceImage
from ...vocabulary import ClassDefinition
from ..files.zip_manifest import ZipManifest
from .classes import ClassSet
from .reference_image import StoredReferenceImage
from .summary import ClassSetSummary


class ClassSetArchive:
    """
    Class set stored as one self-contained ZIP file.

    ``manifest.json`` lists the classes with their phrases, the reference images and the reference boxes; the pixels
    of every reference image are stored losslessly as ``images/<sha256>.png``, so the file restores its image prompts
    on any machine, wherever the original images were. Writing goes through a temporary file, so a failed write
    leaves an existing archive intact.

    ``manifest.json`` looks like::

        {
          "format": "ovir-gui-class-set",
          "version": 1,
          "classes": [{"name": "car", "phrases": ["car", "suv"]}],
          "reference_images": [{"name": "sedan.jpg", "digest": "<sha256>", "file": "images/<sha256>.png"}],
          "reference_boxes": [{"class_name": "car", "image": 0, "xyxy": [12.0, 30.0, 220.0, 140.0]}]
        }

    ``image`` is the index of the box's image in ``reference_images``.
    """

    SUFFIX: ClassVar[str] = ".ovirset"
    FORMAT_NAME: ClassVar[str] = "ovir-gui-class-set"
    FORMAT_VERSION: ClassVar[int] = 1
    MANIFEST_NAME: ClassVar[str] = "manifest.json"
    IMAGE_DIRECTORY: ClassVar[str] = "images"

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

    @classmethod
    def is_archive_path(cls, path: Path) -> bool:
        """
        Whether a path names a class set archive by its suffix.

        Parameters
        ----------
        path : Path
            Candidate file.

        Returns
        -------
        bool
            True for a ``.ovirset`` file name, regardless of case.
        """
        return path.suffix.lower() == cls.SUFFIX

    def read(self) -> ClassSet:
        """
        Read the class set.

        Returns
        -------
        ClassSet
            Classes, reference boxes and the pixels of the reference images.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not a class set archive, its content is invalid, or an image does not match its digest.
        """
        return self._read_with(self._class_set_from)

    def read_summary(self) -> ClassSetSummary:
        """
        Read the counts of the class set from its manifest, without decoding any image.

        Returns
        -------
        ClassSetSummary
            Class names, phrase count and reference image count.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not a class set archive or its manifest is invalid.
        """
        return self._read_with(self._summary_from)

    def read_image(self, digest: str) -> Image.Image:
        """
        Read the pixels of one reference image, without decoding the others.

        Parameters
        ----------
        digest : str
            Digest of the image.

        Returns
        -------
        Image.Image
            RGB pixels matching the digest.

        Raises
        ------
        OSError
            If the file cannot be read.
        ValueError
            If the file is not a class set archive, holds no such image, or the image does not match its digest.
        """

        def image_from(archive: zipfile.ZipFile, manifest: dict[str, JsonValue]) -> Image.Image:
            for value in JsonFieldReader.list_of(manifest.get("reference_images"), "reference_images"):
                entry: dict[str, JsonValue] = JsonFieldReader.object_of(value, "reference image")
                if entry.get("digest") == digest:
                    return self._read_image(archive, entry).pixels
            raise ValueError(f"{self._path.name} holds no reference image with the digest {digest}.")

        return self._read_with(image_from)

    def _read_with[ContentT](self, reader: Callable[[zipfile.ZipFile, dict[str, JsonValue]], ContentT]) -> ContentT:
        def checked_reader(archive: zipfile.ZipFile, manifest: dict[str, JsonValue]) -> ContentT:
            self._require_format(manifest)
            return reader(archive, manifest)

        return ZipManifest(self._path, self.MANIFEST_NAME, "class set archive").read_with(checked_reader)

    def _summary_from(self, archive: zipfile.ZipFile, manifest: dict[str, JsonValue]) -> ClassSetSummary:
        classes: tuple[ClassDefinition, ...] = tuple(
            self._class_of(JsonFieldReader.object_of(entry, "class"))
            for entry in JsonFieldReader.list_of(manifest.get("classes"), "classes")
        )
        return ClassSetSummary(
            class_names=tuple(definition.name for definition in classes),
            phrase_count=sum(len(definition.text_queries) for definition in classes),
            reference_image_count=len(JsonFieldReader.list_of(manifest.get("reference_images"), "reference_images")),
        )

    def _class_set_from(self, archive: zipfile.ZipFile, manifest: dict[str, JsonValue]) -> ClassSet:
        reference_images: list[ReferenceImage] = []
        reference_pixels: dict[ReferenceImage, Image.Image] = {}
        for entry in JsonFieldReader.list_of(manifest.get("reference_images"), "reference_images"):
            stored: StoredReferenceImage = self._read_image(
                archive, JsonFieldReader.object_of(entry, "reference image")
            )
            reference_images.append(stored.reference_image)
            reference_pixels[stored.reference_image] = stored.pixels
        return ClassSet(
            classes=tuple(
                self._class_of(JsonFieldReader.object_of(entry, "class"))
                for entry in JsonFieldReader.list_of(manifest.get("classes"), "classes")
            ),
            reference_boxes=tuple(
                self._box_of(JsonFieldReader.object_of(entry, "reference box"), reference_images)
                for entry in JsonFieldReader.list_of(manifest.get("reference_boxes"), "reference_boxes")
            ),
            reference_pixels=reference_pixels,
        )

    def write(self, class_set: ClassSet) -> None:
        """
        Write the class set, replacing the file.

        Parameters
        ----------
        class_set : ClassSet
            Classes, reference boxes and reference pixels to store.

        Raises
        ------
        OSError
            If the file cannot be written.
        """
        reference_images: tuple[ReferenceImage, ...] = class_set.reference_images
        manifest: dict[str, JsonValue] = {
            "format": self.FORMAT_NAME,
            "version": self.FORMAT_VERSION,
            "classes": [
                {"name": definition.name, "phrases": list(definition.text_queries)} for definition in class_set.classes
            ],
            "reference_images": [
                {"name": image.name, "digest": image.digest, "file": self._image_file_of(image)}
                for image in reference_images
            ],
            "reference_boxes": [
                {
                    "class_name": box.class_name,
                    "image": reference_images.index(box.reference_image),
                    "xyxy": list(box.xyxy),
                }
                for box in class_set.reference_boxes
            ],
        }
        stored_contents: dict[str, bytes] = self._stored_contents_of(
            {self._image_file_of(image) for image in reference_images}
        )
        with (
            AtomicFile(self._path).replacing() as partial_path,
            zipfile.ZipFile(partial_path, "w", compression=zipfile.ZIP_DEFLATED) as archive,
        ):
            archive.writestr(self.MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=2))
            written_files: set[str] = set()
            for image in reference_images:
                image_file: str = self._image_file_of(image)
                if image_file in written_files:
                    continue
                content: bytes | None = stored_contents.get(image_file)
                if content is None:
                    content = self._png_bytes_of(class_set.reference_pixels[image])
                archive.writestr(image_file, content, compress_type=zipfile.ZIP_STORED)
                written_files.add(image_file)

    def _require_format(self, manifest: dict[str, JsonValue]) -> None:
        if manifest.get("format") != self.FORMAT_NAME:
            raise ValueError(f"{self._path.name} is not an OVIR class set.")
        version: JsonValue = manifest.get("version")
        if not isinstance(version, int) or version > self.FORMAT_VERSION:
            raise ValueError(f"{self._path.name} has the unsupported class set version {version!r}.")

    def _read_image(self, archive: zipfile.ZipFile, entry: dict[str, JsonValue]) -> StoredReferenceImage:
        reference_image: ReferenceImage = ReferenceImage(
            name=JsonFieldReader.string_of(entry.get("name"), "reference image name"),
            digest=JsonFieldReader.string_of(entry.get("digest"), "reference image digest"),
        )
        with Image.open(
            io.BytesIO(archive.read(JsonFieldReader.string_of(entry.get("file"), "reference image file")))
        ) as source:
            pixels: Image.Image = source.convert("RGB")
        if ReferenceImage.digest_of(pixels) != reference_image.digest:
            raise ValueError(f"Pixels of the reference image '{reference_image.name}' do not match their digest.")
        return StoredReferenceImage(reference_image=reference_image, pixels=pixels)

    def _class_of(self, entry: dict[str, JsonValue]) -> ClassDefinition:
        return ClassDefinition(
            name=JsonFieldReader.string_of(entry.get("name"), "class name"),
            text_queries=tuple(
                JsonFieldReader.string_of(phrase, "phrase")
                for phrase in JsonFieldReader.list_of(entry.get("phrases"), "phrases")
            ),
        )

    def _box_of(self, entry: dict[str, JsonValue], reference_images: list[ReferenceImage]) -> ReferenceBox:
        image_index: JsonValue = entry.get("image")
        if (
            not isinstance(image_index, int)
            or isinstance(image_index, bool)
            or not (0 <= image_index < len(reference_images))
        ):
            raise ValueError(f"Reference box image must index reference_images. got {image_index!r}")
        left, top, right, bottom = JsonFieldReader.numbers_of(entry.get("xyxy"), "reference box xyxy", 4)
        return ReferenceBox(
            reference_image=reference_images[image_index],
            class_name=JsonFieldReader.string_of(entry.get("class_name"), "reference box class_name"),
            left=left,
            top=top,
            right=right,
            bottom=bottom,
        )

    def _image_file_of(self, reference_image: ReferenceImage) -> str:
        return f"{self.IMAGE_DIRECTORY}/{reference_image.digest}.png"

    def _stored_contents_of(self, image_files: set[str]) -> dict[str, bytes]:
        # Images are named by their digest, so the replaced archive already holds the encoding of an unchanged one.
        if not zipfile.is_zipfile(self._path):
            return {}
        try:
            with zipfile.ZipFile(self._path) as replaced:
                return {name: replaced.read(name) for name in image_files.intersection(replaced.namelist())}
        except zipfile.BadZipFile:
            return {}

    @staticmethod
    def _png_bytes_of(image: Image.Image) -> bytes:
        buffer: io.BytesIO = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()
