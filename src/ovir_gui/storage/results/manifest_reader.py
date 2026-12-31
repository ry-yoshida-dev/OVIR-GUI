import json
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

import numpy as np
from file_handler import JsonFieldReader

from ...data_types import Float64Array, ImageSize, JsonValue, UInt8Array
from ...inference import ClassificationModel, ModelProfile, ProfileOption
from ...media import FrameKey, MediaStamp
from ...prompting import PromptSignature, QueriedClass, QueryKind, ReferenceBox, ReferenceImage
from ...result_library import ResultCatalog, ResultLibrary, StoredResult
from ...results import (
    ClassifierLogits,
    ClassScore,
    EmbeddingLabel,
    FrameResult,
    InstanceMask,
    LabelMode,
    LogitLayout,
    PixelBox,
    RecognitionTask,
    RecognizedInstance,
)
from ..picture_prompts.codec import PicturePromptCodec
from .manifest_writer import ResultsManifestWriter
from .recorded_media import RecordedMedia
from .restored_part import RestoredPart


class ResultsManifestReader:
    """
    Rebuilds results from manifests written by ``ResultsManifestWriter`` and their mask bits.

    Reads the index and the parts of the results folder, and the single archive of earlier versions. Results of media
    files that changed since (other modification time or size) are dropped; results of media files that cannot be
    reached now, such as ones on a disconnected drive, are kept. Rejections of classifications in a version 1
    manifest, which indexed the best class by 0, are moved to the position of that class. Classifications of a manifest
    before version 3 have no logits, so they keep the scores they were stored with; version 3 named the logits of the
    sentences ``"sentences"``. Equal signatures and logit layouts read from several parts are kept once.
    """

    CLASS_INDEXED_VERSION: ClassVar[int] = 2
    SENTENCES_KEY: ClassVar[str] = "sentences"

    def __init__(self) -> None:
        """Start a reader that remembers the signatures, layouts and media files it has read."""
        self._layouts: dict[LogitLayout, LogitLayout] = {}
        self._signatures: dict[PromptSignature, PromptSignature] = {}
        # Parts repeat the signatures, layouts and media files of their run, so each is read once by its text.
        self._layouts_by_text: dict[str, LogitLayout] = {}
        self._signatures_by_text: dict[str, PromptSignature] = {}
        self._media_by_text: dict[str, RecordedMedia] = {}

    def read(self, manifest: dict[str, JsonValue], mask_bits: Sequence[UInt8Array]) -> ResultLibrary:
        """
        Rebuild the profiles of the index, or every stored result of an archive of an earlier version.

        Parameters
        ----------
        manifest : dict[str, JsonValue]
            Parsed index, whose profiles hold no pictures, or manifest of an earlier version.
        mask_bits : Sequence[UInt8Array]
            Packed bits of every mask, indexed by the instances.

        Returns
        -------
        ResultLibrary
            Every profile in order, with the results of the unchanged and unreachable media files.

        Raises
        ------
        ValueError
            If the manifest is of another format or version, or its content is invalid.
        TypeError
            If a field has the wrong type.
        """
        version: int = self._version_of(manifest)
        media: list[RecordedMedia] = self._recorded_media_of(manifest)
        signatures: list[PromptSignature] = self._signatures_of(manifest)
        library: ResultLibrary = ResultLibrary()
        for entry in JsonFieldReader.list_of(manifest.get("profiles"), "profiles"):
            profile_entry: dict[str, JsonValue] = JsonFieldReader.object_of(entry, "profile")
            profile: ModelProfile = self._profile_of(profile_entry)
            catalog: ResultCatalog = library.add(profile)
            for frame_key, stored in self._stored_of(
                profile, profile_entry.get("frames", []), version, media, signatures, [], mask_bits
            ):
                if stored is not None:
                    catalog.restore(frame_key, stored)
        return library

    def read_part(
        self, manifest: dict[str, JsonValue], mask_bits: Sequence[UInt8Array], profile: ModelProfile
    ) -> RestoredPart:
        """
        Rebuild the pictures of one part of the results folder.

        Parameters
        ----------
        manifest : dict[str, JsonValue]
            Parsed part manifest.
        mask_bits : Sequence[UInt8Array]
            Packed bits of every mask, indexed by the instances.
        profile : ModelProfile
            Profile the part belongs to.

        Returns
        -------
        RestoredPart
            Pictures of the unchanged and unreachable media files.

        Raises
        ------
        ValueError
            If the manifest is of another format or version, or its content is invalid.
        TypeError
            If a field has the wrong type.
        """
        version: int = self._version_of(manifest)
        layouts: list[LogitLayout] = []
        for entry in JsonFieldReader.list_of(manifest.get("layouts", []), "layouts"):
            text: str = json.dumps(entry)
            if text not in self._layouts_by_text:
                self._layouts_by_text[text] = self._layout_of(JsonFieldReader.object_of(entry, "layout"))
            layouts.append(self._layouts_by_text[text])
        read: list[tuple[FrameKey, StoredResult | None]] = self._stored_of(
            profile,
            manifest.get("frames"),
            version,
            self._recorded_media_of(manifest),
            self._signatures_of(manifest),
            layouts,
            mask_bits,
        )
        stored: tuple[tuple[FrameKey, StoredResult], ...] = tuple(
            (frame_key, result) for frame_key, result in read if result is not None
        )
        return RestoredPart(stored=stored, is_complete=len(stored) == len(read))

    @staticmethod
    def media_paths_of(manifest: dict[str, JsonValue]) -> tuple[Path, ...]:
        """
        Media files listed in the manifest of a part.

        Parameters
        ----------
        manifest : dict[str, JsonValue]
            Parsed part manifest.

        Returns
        -------
        tuple[Path, ...]
            Paths in the order of the manifest.

        Raises
        ------
        ValueError
            If the manifest is not one of results.
        TypeError
            If a field has the wrong type.
        """
        _ = ResultsManifestReader._version_of(manifest)
        return tuple(
            Path(JsonFieldReader.string_of(JsonFieldReader.object_of(entry, "media").get("path"), "media path"))
            for entry in JsonFieldReader.list_of(manifest.get("media", []), "media")
        )

    @staticmethod
    def _version_of(manifest: dict[str, JsonValue]) -> int:
        if manifest.get("format") != ResultsManifestWriter.FORMAT_NAME:
            raise ValueError("the file is not an OVIR results archive.")
        version: JsonValue = manifest.get("version")
        if not isinstance(version, int) or version > ResultsManifestWriter.FORMAT_VERSION:
            raise ValueError(f"unsupported results archive version {version!r}.")
        return version

    def _recorded_media_of(self, manifest: dict[str, JsonValue]) -> list[RecordedMedia]:
        media: list[RecordedMedia] = []
        for entry in JsonFieldReader.list_of(manifest.get("media", []), "media"):
            text: str = json.dumps(entry)
            if text not in self._media_by_text:
                self._media_by_text[text] = self._media_of(JsonFieldReader.object_of(entry, "media"))
            media.append(self._media_by_text[text])
        return media

    def _signatures_of(self, manifest: dict[str, JsonValue]) -> list[PromptSignature]:
        signatures: list[PromptSignature] = []
        for entry in JsonFieldReader.list_of(manifest.get("signatures", []), "signatures"):
            text: str = json.dumps(entry)
            if text not in self._signatures_by_text:
                signature: PromptSignature = self._signature_of(JsonFieldReader.object_of(entry, "signature"))
                self._signatures_by_text[text] = self._signatures.setdefault(signature, signature)
            signatures.append(self._signatures_by_text[text])
        return signatures

    def _stored_of(
        self,
        profile: ModelProfile,
        frames: JsonValue,
        version: int,
        media: list[RecordedMedia],
        signatures: list[PromptSignature],
        layouts: list[LogitLayout],
        mask_bits: Sequence[UInt8Array],
    ) -> list[tuple[FrameKey, StoredResult | None]]:
        read: list[tuple[FrameKey, StoredResult | None]] = []
        for frame_value in JsonFieldReader.list_of(frames, "frames"):
            frame_entry: dict[str, JsonValue] = JsonFieldReader.object_of(frame_value, "frame")
            media_index: int = JsonFieldReader.integer_of(frame_entry.get("media"), "media")
            if not 0 <= media_index < len(media):
                raise ValueError(f"frame media must index media. got {media_index}")
            recorded: RecordedMedia = media[media_index]
            frame_value_index: JsonValue = frame_entry.get("frame")
            frame_key: FrameKey = FrameKey(
                recorded.path,
                None if frame_value_index is None else JsonFieldReader.integer_of(frame_value_index, "frame"),
            )
            if recorded.is_changed:
                read.append((frame_key, None))
                continue
            signature_index: int = JsonFieldReader.integer_of(frame_entry.get("signature"), "signature")
            if not 0 <= signature_index < len(signatures):
                raise ValueError(f"frame signature must index signatures. got {signature_index}")
            result: FrameResult = self._result_of(profile, frame_entry, layouts, mask_bits)
            rejected: frozenset[int] = frozenset(
                JsonFieldReader.integer_of(index, "rejected")
                for index in JsonFieldReader.list_of(frame_entry.get("rejected", []), "rejected")
            )
            if result.class_scores and version < self.CLASS_INDEXED_VERSION:
                rejected = self._class_indexed(result, rejected)
            seconds: JsonValue = frame_entry.get("seconds")
            read.append(
                (
                    frame_key,
                    StoredResult(
                        result=result,
                        signature=signatures[signature_index],
                        media_stamp=recorded.stamp,
                        rejected_indices=rejected,
                        inference_seconds=None if seconds is None else JsonFieldReader.number_of(seconds, "seconds"),
                    ),
                )
            )
        return read

    @staticmethod
    def _media_of(entry: dict[str, JsonValue]) -> RecordedMedia:
        path: Path = Path(JsonFieldReader.string_of(entry.get("path"), "media path"))
        stamp: MediaStamp = MediaStamp(
            mtime_ns=JsonFieldReader.integer_of(entry.get("mtime_ns"), "mtime_ns"),
            size=JsonFieldReader.integer_of(entry.get("size"), "size"),
        )
        try:
            is_changed: bool = MediaStamp.from_path(path) != stamp
        except OSError:
            is_changed = False
        return RecordedMedia(path=path, stamp=stamp, is_changed=is_changed)

    @staticmethod
    def _profile_of(entry: dict[str, JsonValue]) -> ModelProfile:
        options: list[ProfileOption] = []
        for option_value in JsonFieldReader.list_of(entry.get("options"), "options"):
            pair: list[JsonValue] = JsonFieldReader.list_of(option_value, "option")
            if len(pair) != 2:
                raise ValueError(f"an option needs a name and a value. got {pair}")
            options.append(
                ProfileOption(
                    JsonFieldReader.string_of(pair[0], "option"), JsonFieldReader.string_of(pair[1], "option")
                )
            )
        return ModelProfile(
            task=RecognitionTask(JsonFieldReader.string_of(entry.get("task"), "task")),
            backend=JsonFieldReader.string_of(entry.get("backend"), "backend"),
            model_name=JsonFieldReader.string_of(entry.get("model"), "model"),
            weights_path=JsonFieldReader.string_of(entry.get("weights"), "weights"),
            device=JsonFieldReader.string_of(entry.get("device"), "device"),
            precision=JsonFieldReader.string_of(entry.get("precision"), "precision"),
            options=tuple(options),
            query_kinds=frozenset(
                QueryKind(JsonFieldReader.string_of(kind, "query kind"))
                for kind in JsonFieldReader.list_of(entry.get("query_kinds", ["text"]), "query_kinds")
            ),
            is_sequential=JsonFieldReader.boolean_of(entry.get("is_sequential", False), "is_sequential"),
        )

    @staticmethod
    def _signature_of(entry: dict[str, JsonValue]) -> PromptSignature:
        classes: list[QueriedClass] = []
        for class_value in JsonFieldReader.list_of(entry.get("classes"), "classes"):
            class_entry: dict[str, JsonValue] = JsonFieldReader.object_of(class_value, "class")
            name: str = JsonFieldReader.string_of(class_entry.get("name"), "class name")
            boxes: list[ReferenceBox] = []
            for box_value in JsonFieldReader.list_of(class_entry.get("boxes", []), "boxes"):
                box_entry: dict[str, JsonValue] = JsonFieldReader.object_of(box_value, "box")
                left, top, right, bottom = JsonFieldReader.numbers_of(box_entry.get("xyxy"), "reference box xyxy", 4)
                boxes.append(
                    ReferenceBox(
                        reference_image=ReferenceImage(
                            name=JsonFieldReader.string_of(box_entry.get("image"), "image"),
                            digest=JsonFieldReader.string_of(box_entry.get("digest"), "digest"),
                        ),
                        class_name=name,
                        left=left,
                        top=top,
                        right=right,
                        bottom=bottom,
                    )
                )
            classes.append(
                QueriedClass(
                    name=name,
                    phrases=frozenset(
                        JsonFieldReader.string_of(phrase, "phrase")
                        for phrase in JsonFieldReader.list_of(class_entry.get("phrases"), "phrases")
                    ),
                    reference_boxes=frozenset(boxes),
                    exemplar_boxes=frozenset(
                        PicturePromptCodec.exemplar_of(value)
                        for value in JsonFieldReader.list_of(class_entry.get("exemplars", []), "exemplars")
                    ),
                    object_marks=frozenset(
                        PicturePromptCodec.mark_of(value)
                        for value in JsonFieldReader.list_of(class_entry.get("marks", []), "marks")
                    ),
                )
            )
        return PromptSignature(tuple(classes))

    @staticmethod
    def _class_indexed(result: FrameResult, rejected: frozenset[int]) -> frozenset[int]:
        if 0 not in rejected:
            return frozenset()
        return frozenset({result.findings_of(LabelMode.SINGLE_LABEL)[0].index})

    def _result_of(
        self,
        profile: ModelProfile,
        entry: dict[str, JsonValue],
        layouts: list[LogitLayout],
        mask_bits: Sequence[UInt8Array],
    ) -> FrameResult:
        task: RecognitionTask = profile.task
        size: list[JsonValue] = JsonFieldReader.list_of(entry.get("size"), "size")
        if len(size) != 2:
            raise ValueError(f"size needs a width and a height. got {size}")
        image_size: ImageSize = ImageSize(
            width=JsonFieldReader.integer_of(size[0], "width"), height=JsonFieldReader.integer_of(size[1], "height")
        )
        if task is RecognitionTask.CLASSIFICATION:
            scores: list[ClassScore] = []
            for score_value in JsonFieldReader.list_of(entry.get("scores"), "scores"):
                fields: list[JsonValue] = JsonFieldReader.list_of(score_value, "score")
                if len(fields) not in (4, 5, 6):
                    raise ValueError(f"a score needs 4 to 6 fields. got {fields}")
                similarity: JsonValue = fields[4] if len(fields) >= 5 else None
                template: JsonValue = fields[5] if len(fields) == 6 else None
                scores.append(
                    ClassScore(
                        class_name=JsonFieldReader.string_of(fields[0], "class"),
                        score=JsonFieldReader.number_of(fields[1], "score"),
                        logit=JsonFieldReader.number_of(fields[2], "logit"),
                        matched_prompt=None
                        if fields[3] is None
                        else JsonFieldReader.string_of(fields[3], "matched prompt"),
                        similarity=None if similarity is None else JsonFieldReader.number_of(similarity, "similarity"),
                        matched_template=None if template is None else JsonFieldReader.string_of(template, "template"),
                    )
                )
            logits_value: JsonValue = entry.get("logits")
            return FrameResult(
                task=task,
                image_size=image_size,
                class_scores=tuple(scores),
                native_label_mode=ClassificationModel.native_label_mode_of(profile.backend),
                embedding_logits=None
                if logits_value is None
                else self._logits_of(
                    JsonFieldReader.object_of(logits_value, "logits"),
                    tuple(score.class_name for score in scores),
                    layouts,
                ),
            )
        return FrameResult(
            task=task,
            image_size=image_size,
            instances=tuple(
                self._instance_of(JsonFieldReader.list_of(value, "instance"), mask_bits)
                for value in JsonFieldReader.list_of(entry.get("instances"), "instances")
            ),
        )

    def _logits_of(
        self, entry: dict[str, JsonValue], class_names: tuple[str, ...], layouts: list[LogitLayout]
    ) -> ClassifierLogits:
        # Logits of version 4 and earlier hold their layout, taking the class names from the scores.
        if "layout" not in entry:
            return self._inline_logits_of(entry, class_names)
        layout_index: int = JsonFieldReader.integer_of(entry.get("layout"), "layout")
        if not 0 <= layout_index < len(layouts):
            raise ValueError(f"logits must index layouts. got {layout_index}")
        values: Float64Array = self._number_array_of(entry.get("values"), "logits")
        layout: LogitLayout = layouts[layout_index]
        if values.shape[0] != len(layout.embeddings):
            raise ValueError(
                f"logits need one value per text vector. got {values.shape[0]} for {len(layout.embeddings)}"
            )
        return ClassifierLogits(layout=layout, values=values)

    def _layout_of(self, entry: dict[str, JsonValue]) -> LogitLayout:
        embeddings: list[EmbeddingLabel] = []
        for embedding_value in JsonFieldReader.list_of(entry.get("embeddings"), "embeddings"):
            fields: list[JsonValue] = JsonFieldReader.list_of(embedding_value, "embedding")
            if len(fields) != 3:
                raise ValueError(f"a text vector of a layout needs 3 fields. got {fields}")
            embeddings.append(self._embedding_of(fields))
        layout: LogitLayout = LogitLayout(
            class_names=tuple(
                JsonFieldReader.string_of(name, "class")
                for name in JsonFieldReader.list_of(entry.get("classes"), "classes")
            ),
            prompt_labels=self._prompt_labels_of(entry),
            embeddings=tuple(embeddings),
            logit_scale=JsonFieldReader.number_of(entry.get("scale"), "scale"),
            logit_bias=JsonFieldReader.number_of(entry.get("bias"), "bias"),
        )
        return self._interned(layout)

    def _inline_logits_of(self, entry: dict[str, JsonValue], class_names: tuple[str, ...]) -> ClassifierLogits:
        embeddings_value: JsonValue = entry.get("embeddings", entry.get(self.SENTENCES_KEY))
        embeddings: list[EmbeddingLabel] = []
        values: list[float] = []
        for embedding_value in JsonFieldReader.list_of(embeddings_value, "embeddings"):
            fields: list[JsonValue] = JsonFieldReader.list_of(embedding_value, "embedding")
            if len(fields) != 4:
                raise ValueError(f"a text vector needs 4 fields. got {fields}")
            embeddings.append(self._embedding_of(fields))
            values.append(JsonFieldReader.number_of(fields[3], "logit"))
        layout: LogitLayout = LogitLayout(
            class_names=class_names,
            prompt_labels=self._prompt_labels_of(entry),
            embeddings=tuple(embeddings),
            logit_scale=JsonFieldReader.number_of(entry.get("scale"), "scale"),
            logit_bias=JsonFieldReader.number_of(entry.get("bias"), "bias"),
        )
        return ClassifierLogits(layout=self._interned(layout), values=np.array(values, dtype=np.float64))

    def _interned(self, layout: LogitLayout) -> LogitLayout:
        # The pictures of a run share one layout instead of keeping thousands of equal labels each.
        return self._layouts.setdefault(layout, layout)

    @staticmethod
    def _number_array_of(value: JsonValue, description: str) -> Float64Array:
        """Read a JSON array of numbers of any length at once, e.g. thousands of logits, rejecting booleans."""
        values: list[JsonValue] = JsonFieldReader.list_of(value, description)
        if not all(type(item) is float or type(item) is int for item in values):
            raise TypeError(f"{description} must hold numbers only.")
        return np.array(values, dtype=np.float64)

    @staticmethod
    def _embedding_of(fields: list[JsonValue]) -> EmbeddingLabel:
        return EmbeddingLabel(
            class_index=JsonFieldReader.integer_of(fields[0], "vector class"),
            prompt_index=None if fields[1] is None else JsonFieldReader.integer_of(fields[1], "vector prompt"),
            template=None if fields[2] is None else JsonFieldReader.string_of(fields[2], "template"),
        )

    @staticmethod
    def _prompt_labels_of(entry: dict[str, JsonValue]) -> tuple[str, ...]:
        return tuple(
            JsonFieldReader.string_of(label, "prompt")
            for label in JsonFieldReader.list_of(entry.get("prompts"), "prompts")
        )

    @staticmethod
    def _instance_of(fields: list[JsonValue], mask_bits: Sequence[UInt8Array]) -> RecognizedInstance:
        if len(fields) < 5:
            raise ValueError(f"an instance needs at least 5 fields. got {fields}")
        mask_index: int = JsonFieldReader.integer_of(fields[4], "mask")
        mask: InstanceMask | None = None
        if mask_index >= 0:
            if mask_index >= len(mask_bits) or len(fields) < 6:
                raise ValueError(f"mask {mask_index} is missing.")
            crop: list[int] = [
                JsonFieldReader.integer_of(value, "mask crop") for value in JsonFieldReader.list_of(fields[5], "crop")
            ]
            if len(crop) != 5:
                raise ValueError(f"a mask crop needs 5 numbers. got {crop}")
            mask = InstanceMask(
                left=crop[0],
                top=crop[1],
                width=crop[2],
                height=crop[3],
                packed_bits=np.asarray(mask_bits[mask_index], dtype=np.uint8),
                area=crop[4],
            )
        return RecognizedInstance(
            class_name=JsonFieldReader.string_of(fields[0], "class"),
            matched_prompt=JsonFieldReader.string_of(fields[1], "matched prompt"),
            confidence=JsonFieldReader.number_of(fields[2], "confidence"),
            box=PixelBox.from_corners(JsonFieldReader.numbers_of(fields[3], "box", 4)),
            mask=mask,
        )
