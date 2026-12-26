from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from ...data_types import JsonValue, UInt8Array
from ...inference import ModelProfile
from ...media import FrameKey, MediaStamp
from ...prompting import PromptSignature, QueriedClass, ReferenceBox
from ...result_library import StoredResult
from ...results import ClassifierLogits, FrameResult, InstanceMask, LogitLayout, RecognizedInstance
from ..picture_prompts.codec import PicturePromptCodec


class ResultsManifestWriter:
    """
    Converts the profiles of the results folder into its index, and stored pictures into the manifest of one part.

    Prompt signatures and logit layouts shared by many pictures are written once per part and referenced by index, and
    so are the bits of every mask. Each media file is recorded with the modification time and size it had when its
    pictures were read, so results of files changed since are dropped when read back; a file changed between two
    recognitions is listed once per stamp.

    The index lists the profiles in order::

        {"format": "ovir-gui-results", "version": 5, "profiles": [{"task": "detection", "backend": ..., ...}]}

    A part holds pictures of one profile::

        {
          "format": "ovir-gui-results", "version": 5,
          "media": [{"path": "/data/a.mp4", "mtime_ns": 1, "size": 2}],
          "signatures": [{"classes": [{"name": "car", "phrases": ["car"], "boxes": [...]}]}],
          "layouts": [{"classes": ["dog"], "scale": 100.0, "bias": 0.0, "prompts": ["dog"],
                       "embeddings": [[0, 0, "{}"]]}],
          "frames": [
            {"media": 0, "frame": 30, "size": [1280, 720], "signature": 0, "rejected": [1], "seconds": 0.18,
             "instances": [["car", "car", 0.8, [10, 20, 200, 120], -1]]}
          ]
        }

    ``"seconds"`` is the time the model spent on the picture, left out for results stored before it was recorded.

    Versions up to 4 kept every result in one manifest, each profile entry holding its ``"frames"``.

    A classification frame holds ``"scores": [[class, score, logit, matched prompt, similarity, matched template],
    ...]`` instead of instances, ``similarity`` and ``matched template`` being ``null`` or left out for results stored
    before they were recorded; ``matched prompt`` is ``null`` once the prompts of the class were merged, ``matched
    template`` for a reference image and once the templates were merged. Rejected findings are indexed by the position
    of their class score or instance; version 1 indexed the only finding of a classification, its best class, by 0. A
    classification frame also holds ``"logits": {"layout": 0, "values": [...]}``, the logit of every text vector of
    the layout the scores were computed from. A layout lists every text vector as ``[class, prompt, template]``,
    ``class`` and ``prompt`` indexing its ``classes`` and ``prompts``, ``prompt`` and ``template`` being
    ``null`` once merged. Up to version 4 the logits held their layout inline, ``"embeddings"`` listing ``[class,
    prompt, template, logit]``; version 3 held the sentences alone, under ``"sentences"``. The fifth field of an
    instance indexes ``mask_bits`` (``-1`` without a mask) and is followed by the crop ``[left, top, width, height,
    area]`` of the mask.
    """

    FORMAT_NAME: ClassVar[str] = "ovir-gui-results"
    FORMAT_VERSION: ClassVar[int] = 5

    def __init__(self) -> None:
        """Start a writer with no media files, signatures or layouts listed yet."""
        self._media_indices: dict[tuple[Path, MediaStamp], int] = {}
        self._media_entries: list[JsonValue] = []
        self._signature_indices: dict[PromptSignature, int] = {}
        self._signature_entries: list[JsonValue] = []
        self._layout_indices: dict[LogitLayout, int] = {}
        self._layout_entries: list[JsonValue] = []
        self._mask_bits: list[UInt8Array] = []

    @classmethod
    def index_of(cls, profiles: Sequence[ModelProfile]) -> dict[str, JsonValue]:
        """
        Convert the profiles into the index of the results folder.

        Parameters
        ----------
        profiles : Sequence[ModelProfile]
            Every profile, in order.

        Returns
        -------
        dict[str, JsonValue]
            Index manifest.
        """
        return {
            "format": cls.FORMAT_NAME,
            "version": cls.FORMAT_VERSION,
            "profiles": [cls._profile_entry(profile) for profile in profiles],
        }

    def convert(self, stored: Sequence[tuple[FrameKey, StoredResult]]) -> tuple[dict[str, JsonValue], list[UInt8Array]]:
        """
        Convert the stored pictures of one part; use a new writer for each part.

        Parameters
        ----------
        stored : Sequence[tuple[FrameKey, StoredResult]]
            Pictures with their results, in order.

        Returns
        -------
        tuple[dict[str, JsonValue], list[UInt8Array]]
            Part manifest and the bits of every mask it indexes.
        """
        frames: list[JsonValue] = [self._frame_entry(frame_key, result) for frame_key, result in stored]
        manifest: dict[str, JsonValue] = {
            "format": self.FORMAT_NAME,
            "version": self.FORMAT_VERSION,
            "media": self._media_entries,
            "signatures": self._signature_entries,
            "layouts": self._layout_entries,
            "frames": frames,
        }
        return manifest, self._mask_bits

    @staticmethod
    def _profile_entry(profile: ModelProfile) -> JsonValue:
        return {
            "task": profile.task.value,
            "backend": profile.backend,
            "model": profile.model_name,
            "weights": profile.weights_path,
            "device": profile.device,
            "precision": profile.precision,
            "options": [[option.name, option.value] for option in profile.options],
            "query_kinds": list[JsonValue](sorted(kind.value for kind in profile.query_kinds)),
            "is_sequential": profile.is_sequential,
        }

    def _frame_entry(self, frame_key: FrameKey, stored: StoredResult) -> JsonValue:
        result: FrameResult = stored.result
        entry: dict[str, JsonValue] = {
            "media": self._media_index_of(frame_key.path, stored.media_stamp),
            "frame": frame_key.frame_index,
            "size": [result.image_size.width, result.image_size.height],
            "signature": self._signature_index_of(stored.signature),
            "rejected": list[JsonValue](sorted(stored.rejected_indices)),
        }
        if stored.inference_seconds is not None:
            entry["seconds"] = stored.inference_seconds
        if result.class_scores:
            entry["scores"] = [
                [
                    score.class_name,
                    score.score,
                    score.logit,
                    score.matched_prompt,
                    score.similarity,
                    score.matched_template,
                ]
                for score in result.class_scores
            ]
            if result.embedding_logits is not None:
                entry["logits"] = self._logits_entry(result.embedding_logits)
        else:
            entry["instances"] = [self._instance_entry(instance) for instance in result.instances]
        return entry

    def _logits_entry(self, logits: ClassifierLogits) -> JsonValue:
        layout: LogitLayout = logits.layout
        if layout not in self._layout_indices:
            self._layout_indices[layout] = len(self._layout_entries)
            self._layout_entries.append(
                {
                    "classes": list[JsonValue](layout.class_names),
                    "scale": layout.logit_scale,
                    "bias": layout.logit_bias,
                    "prompts": list[JsonValue](layout.prompt_labels),
                    "embeddings": [
                        [embedding.class_index, embedding.prompt_index, embedding.template]
                        for embedding in layout.embeddings
                    ],
                }
            )
        return {"layout": self._layout_indices[layout], "values": logits.values.tolist()}

    def _instance_entry(self, instance: RecognizedInstance) -> JsonValue:
        fields: list[JsonValue] = [
            instance.class_name,
            instance.matched_prompt,
            instance.confidence,
            list(instance.box.xyxy),
        ]
        mask: InstanceMask | None = instance.mask
        if mask is None:
            fields.append(-1)
            return fields
        fields.append(len(self._mask_bits))
        fields.append([mask.left, mask.top, mask.width, mask.height, mask.area])
        self._mask_bits.append(mask.packed_bits)
        return fields

    def _media_index_of(self, path: Path, stamp: MediaStamp) -> int:
        if (path, stamp) not in self._media_indices:
            self._media_indices[path, stamp] = len(self._media_entries)
            self._media_entries.append({"path": str(path), "mtime_ns": stamp.mtime_ns, "size": stamp.size})
        return self._media_indices[path, stamp]

    def _signature_index_of(self, signature: PromptSignature) -> int:
        if signature not in self._signature_indices:
            self._signature_indices[signature] = len(self._signature_entries)
            self._signature_entries.append(
                {"classes": [self._class_entry(queried_class) for queried_class in signature.classes]}
            )
        return self._signature_indices[signature]

    @staticmethod
    def _class_entry(queried_class: QueriedClass) -> JsonValue:
        boxes: list[ReferenceBox] = sorted(
            queried_class.reference_boxes, key=lambda box: (box.reference_image.digest, box.xyxy)
        )
        entry: dict[str, JsonValue] = {
            "name": queried_class.name,
            "phrases": list[JsonValue](sorted(queried_class.phrases)),
            "boxes": [
                {"image": box.reference_image.name, "digest": box.reference_image.digest, "xyxy": list(box.xyxy)}
                for box in boxes
            ],
        }
        if queried_class.exemplar_boxes:
            entry["exemplars"] = [
                PicturePromptCodec.exemplar_entry(box)
                for box in sorted(
                    queried_class.exemplar_boxes, key=lambda box: (box.frame_key.sort_key(), box.xyxy, box.is_positive)
                )
            ]
        if queried_class.object_marks:
            entry["marks"] = [
                PicturePromptCodec.mark_entry(mark)
                for mark in sorted(
                    queried_class.object_marks, key=lambda mark: (mark.frame_key.sort_key(), mark.object_id)
                )
            ]
        return entry
