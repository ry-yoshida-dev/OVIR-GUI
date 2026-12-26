import asyncio
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from ...data_types import JsonObject, JsonValue
from ...inference import ModelProfile
from ...result_library import ResultCatalog, StoredResult
from ...results import FrameResult, RecognizedInstance
from ...review import ReviewFilter
from ...workspace import Workspace
from ..json_encoder import JsonEncoder
from .described_picture import DescribedPicture


class ObjectDocumentBuilder:
    """
    Self-describing JSON documents of the recognized objects of pictures.

    They are handed to applications embedding the user interface, such as a GIS that places the outlines on a map.

    Coordinates are pixels of the upright picture (EXIF orientation applied) with the origin at the top-left corner,
    so the embedding application maps them onto its own coordinate system.
    """

    FORMAT_NAME: ClassVar[str] = "ovir-gui-objects"
    FORMAT_VERSION: ClassVar[int] = 1
    COORDINATE_SPACE: ClassVar[str] = "pixels of the upright picture (EXIF orientation applied), origin at top-left"

    async def results(self, workspace: Workspace, paths: Iterable[Path] | None) -> bytes:
        """
        Kept findings of the shown model on open media files: neither rejected nor below their class minimum.

        The results are gathered on the event loop, then reviewed and their outlines traced on another thread.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.
        paths : Iterable[Path] | None
            Open files to describe; ``None`` describes every open file.

        Returns
        -------
        bytes
            JSON of every recognized picture of the files with its kept detections or segmented instances; empty for a
            classification.

        Raises
        ------
        KeyError
            If a file is not open.
        """
        catalog: ResultCatalog | None = workspace.read_model.shown_catalog()
        profile: ModelProfile | None = workspace.shown_profile
        review_filter: ReviewFilter = workspace.review.review_filter
        open_paths: list[Path] = self._paths_of(workspace, paths)
        if catalog is None or profile is None:
            return self._document(None, [])
        described: list[DescribedPicture] = []
        for path in open_paths:
            for frame_key in catalog.keys_of(path):
                stored: StoredResult | None = catalog.stored_of(frame_key)
                if stored is None or stored.result.class_scores:
                    continue
                described.append(DescribedPicture(frame_key, stored))
        return await asyncio.to_thread(
            lambda: self._document(
                profile.label, [JsonEncoder.encode(self._picture(picture, review_filter)) for picture in described]
            )
        )

    @staticmethod
    def _paths_of(workspace: Workspace, paths: Iterable[Path] | None) -> list[Path]:
        if paths is None:
            return [item.path for item in workspace.media]
        return [workspace.media_item(path).path for path in paths]

    def _document(self, model_label: str | None, pictures: list[bytes]) -> bytes:
        document: JsonObject = {
            "format": self.FORMAT_NAME,
            "version": self.FORMAT_VERSION,
            "model": model_label,
            "coordinate_space": self.COORDINATE_SPACE,
        }
        return JsonEncoder.encode_with_list(document, "pictures", pictures)

    def _picture(self, picture: DescribedPicture, review_filter: ReviewFilter) -> JsonObject:
        result: FrameResult = picture.stored.result
        kept: list[int] = sorted(picture.stored.kept_indices(review_filter))
        return {
            "path": str(picture.frame_key.path),
            "frame": picture.frame_key.frame_index,
            "width": result.image_size.width,
            "height": result.image_size.height,
            "objects": [self._object(index, result.instances[index]) for index in kept],
        }

    @staticmethod
    def _object(index: int, instance: RecognizedInstance) -> JsonObject:
        polygons: list[JsonValue] = (
            [] if instance.mask is None else [[[x, y] for x, y in polygon] for polygon in instance.mask.polygons()]
        )
        return {
            "index": index,
            "class_name": instance.class_name,
            "matched_prompt": instance.matched_prompt,
            "confidence": instance.confidence,
            "box": list[JsonValue](instance.box.xyxy),
            "area": instance.area,
            "polygons": polygons,
        }
