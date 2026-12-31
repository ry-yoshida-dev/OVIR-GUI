import json
from pathlib import Path

import cv2
import numpy as np
import pytest
from open_vocabulary_classification import (
    AggregationMethod,
    AggregationStep,
    AggregationTiming,
    AggregationUnit,
    PromptAggregation,
)

from ovir_gui.data_types import ImageSize, JsonValue
from ovir_gui.inference import ComputeDevice, ComputePrecision, ModelProfile, ModelSelection, ProfileOption
from ovir_gui.media import FrameKey, InferenceMode, MediaStamp
from ovir_gui.prompting import PromptSignature, QueriedClass
from ovir_gui.result_library import ResultCatalog, ResultLibrary, StoredResult
from ovir_gui.results import (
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
from ovir_gui.review import ClassThresholds, DuplicateSuppression
from ovir_gui.storage import (
    ClassThresholdStore,
    DuplicateSuppressionStore,
    ResultsArchive,
    ResultsStore,
    Session,
    SessionMedia,
    SessionStore,
    SessionTaskSettings,
    TextTemplateStore,
)
from ovir_gui.storage.results.manifest_writer import ResultsManifestWriter


class TestStoreRoundTrips:
    """
    Every store reads back what it wrote: the session, the class minimums, the duplicate suppression, the saved text
    templates and the results archive with masks, rejections and embedding logits.
    """

    def test_session_round_trip(self, tmp_path: Path) -> None:
        media_path: Path = tmp_path / "picture.png"
        selection: ModelSelection = ModelSelection(
            task=RecognitionTask.DETECTION,
            backend="owl_vit",
            preset_name="v2_base_patch16",
            device=ComputeDevice.CPU,
            precision=ComputePrecision.FLOAT32,
            confidence_threshold=0.25,
            nms_iou_threshold=0.5,
            batch_size=2,
            picture_long_side_limit=2048,
        )
        video_path: Path = tmp_path / "clip.mp4"
        session: Session = Session(
            media={
                RecognitionTask.DETECTION: SessionMedia(paths=(media_path,), current_path=media_path),
                RecognitionTask.CLASSIFICATION: SessionMedia(
                    paths=(media_path, video_path), current_path=video_path, current_frame_index=6
                ),
            },
            task=RecognitionTask.DETECTION,
            task_settings={
                RecognitionTask.DETECTION: SessionTaskSettings(
                    frame_step=7, inference_mode=InferenceMode.ALL, is_auto_inference=False
                ),
                RecognitionTask.SEGMENTATION: SessionTaskSettings(frame_step=2),
            },
            selections={
                RecognitionTask.DETECTION: selection,
                RecognitionTask.CLASSIFICATION: ModelSelection(
                    task=RecognitionTask.CLASSIFICATION,
                    backend="clip",
                    preset_name="openai_vit_b16",
                    device=ComputeDevice.CPU,
                    precision=ComputePrecision.FLOAT32,
                    tiling_grid_sizes=(2, 4),
                    aggregation=PromptAggregation(
                        (
                            AggregationStep(
                                AggregationUnit.TEMPLATE_AND_PROMPT,
                                AggregationTiming.SIMILARITY,
                                AggregationMethod.LOGSUMEXP,
                            ),
                        )
                    ),
                ),
            },
        )
        store: SessionStore = SessionStore(tmp_path / "data")
        store.save(session)
        assert store.load() == session

    def test_media_list_of_earlier_sessions_goes_to_their_task(self, tmp_path: Path) -> None:
        store: SessionStore = SessionStore(tmp_path)
        media_path: Path = tmp_path / "picture.png"
        content: str = json.dumps(
            {"media": [str(media_path)], "current": str(media_path), "frame": None, "task": "segmentation"}
        )
        _ = (tmp_path / SessionStore.FILE_NAME).write_text(content, "utf-8")
        loaded: Session = store.load()
        assert loaded.media == {
            RecognitionTask.SEGMENTATION: SessionMedia(paths=(media_path,), current_path=media_path),
        }

    def test_unknown_inference_mode_is_dropped(self, tmp_path: Path) -> None:
        store: SessionStore = SessionStore(tmp_path)
        store.save(
            Session(
                task_settings={
                    RecognitionTask.DETECTION: SessionTaskSettings(frame_step=3, inference_mode=InferenceMode.SHOWN)
                }
            )
        )
        content: str = (tmp_path / SessionStore.FILE_NAME).read_text("utf-8").replace('"shown"', '"everything"')
        _ = (tmp_path / SessionStore.FILE_NAME).write_text(content, "utf-8")
        loaded: Session = store.load()
        assert loaded.task_settings == {RecognitionTask.DETECTION: SessionTaskSettings(frame_step=3)}

    def test_shared_choices_of_earlier_sessions_go_to_every_task(self, tmp_path: Path) -> None:
        store: SessionStore = SessionStore(tmp_path)
        content: str = json.dumps({"frame_step": 5, "inference_mode": "all", "is_auto_inference": False})
        _ = (tmp_path / SessionStore.FILE_NAME).write_text(content, "utf-8")
        loaded: Session = store.load()
        shared: SessionTaskSettings = SessionTaskSettings(
            frame_step=5, inference_mode=InferenceMode.ALL, is_auto_inference=False
        )
        assert loaded.task_settings == dict.fromkeys(RecognitionTask, shared)

    def test_one_tiling_grid_of_earlier_sessions_is_read_as_a_list(self, tmp_path: Path) -> None:
        store: SessionStore = SessionStore(tmp_path)
        selection: ModelSelection = ModelSelection(
            task=RecognitionTask.CLASSIFICATION,
            backend="clip",
            preset_name="openai_vit_b16",
            device=ComputeDevice.CPU,
            precision=ComputePrecision.FLOAT32,
            tiling_grid_sizes=(3,),
        )
        store.save(Session(selections={RecognitionTask.CLASSIFICATION: selection}))
        path: Path = tmp_path / SessionStore.FILE_NAME
        content = json.loads(path.read_text("utf-8"))
        assert content["selections"][0]["tiling"] == [3]
        content["selections"][0]["tiling"] = 3
        _ = path.write_text(json.dumps(content), "utf-8")
        assert store.load().selections == {RecognitionTask.CLASSIFICATION: selection}

    def test_class_thresholds_round_trip(self, tmp_path: Path) -> None:
        thresholds: dict[RecognitionTask, ClassThresholds] = {
            RecognitionTask.DETECTION: ClassThresholds(0.3, {"car": 0.4}, {"car": {"suv": 0.6}}),
            RecognitionTask.CLASSIFICATION: ClassThresholds(0.1),
        }
        ClassThresholdStore(tmp_path).save(thresholds)
        loaded: dict[RecognitionTask, ClassThresholds] = ClassThresholdStore(tmp_path).load()
        assert {task: loaded[task] for task in thresholds} == thresholds

    def test_duplicate_suppression_round_trip(self, tmp_path: Path) -> None:
        suppressions: dict[RecognitionTask, DuplicateSuppression] = {
            RecognitionTask.SEGMENTATION: DuplicateSuppression(True, 0.45, {"car": 0.7}),
        }
        DuplicateSuppressionStore(tmp_path).save(suppressions)
        loaded: dict[RecognitionTask, DuplicateSuppression] = DuplicateSuppressionStore(tmp_path).load()
        assert {task: loaded[task] for task in suppressions} == suppressions

    def test_text_templates_round_trip(self, tmp_path: Path) -> None:
        store: TextTemplateStore = TextTemplateStore(tmp_path / "data")
        assert store.load() is None
        templates: tuple[str, ...] = ("a photo of a {}.", "a {} on the street.")
        store.save(templates)
        assert store.load() == templates

    def test_results_archive_round_trip(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "picture.png"
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        dense: np.ndarray = np.zeros((16, 24), dtype=bool)
        dense[2:8, 3:9] = True
        mask: InstanceMask | None = InstanceMask.from_dense(dense)
        assert mask is not None
        profile: ModelProfile = ModelProfile(
            task=RecognitionTask.SEGMENTATION,
            backend="sam2",
            model_name="hiera_tiny",
            weights_path="weights",
            device="cpu",
            precision="fp32",
            options=(ProfileOption("NMS", "off"),),
        )
        result: FrameResult = FrameResult(
            task=RecognitionTask.SEGMENTATION,
            image_size=ImageSize(24, 16),
            instances=(
                RecognizedInstance("car", "car", 0.8, PixelBox(3.0, 2.0, 9.0, 8.0), mask),
                RecognizedInstance("car", "suv", 0.4, PixelBox(3.0, 2.0, 9.0, 8.0), mask),
            ),
        )
        signature: PromptSignature = PromptSignature(
            (QueriedClass(name="car", phrases=frozenset({"car", "suv"}), reference_boxes=frozenset()),)
        )
        library: ResultLibrary = ResultLibrary()
        library.record(profile, FrameKey(image_path), result, signature, MediaStamp.from_path(image_path), 0.25)
        library.catalog_of(profile).set_accepted(FrameKey(image_path), [1], False)
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        loaded: ResultLibrary = ResultsStore(tmp_path / "data").load()
        assert self._converted(loaded) == self._converted(library)
        assert loaded.catalog_of(profile).median_inference_seconds == 0.25
        assert not any(path.name.endswith(".partial") for path in store.path.rglob("*"))

    def test_results_of_unreachable_media_survive_a_save(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "drive" / "picture.png"
        image_path.parent.mkdir()
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        profile: ModelProfile = self._detection_profile()
        library: ResultLibrary = ResultLibrary()
        self._record_detection(library, profile, image_path)
        ResultsStore(tmp_path / "data").write(ResultsStore(tmp_path / "data").snapshot(library))
        image_path.parent.rename(tmp_path / "unplugged")
        disconnected: ResultsStore = ResultsStore(tmp_path / "data")
        disconnected.write(disconnected.snapshot(disconnected.load()))
        (tmp_path / "unplugged").rename(image_path.parent)
        assert ResultsStore(tmp_path / "data").load().catalog_of(profile).stored_of(FrameKey(image_path)) is not None

    def test_results_of_changed_media_are_dropped(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "picture.png"
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        profile: ModelProfile = self._detection_profile()
        library: ResultLibrary = ResultLibrary()
        self._record_detection(library, profile, image_path)
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        _ = cv2.imwrite(str(image_path), np.zeros((32, 48, 3), dtype=np.uint8))
        assert ResultsStore(tmp_path / "data").load().catalog_of(profile).stored_of(FrameKey(image_path)) is None

    def test_results_survive_a_drive_unplugged_while_the_application_runs(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "drive" / "picture.png"
        image_path.parent.mkdir()
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        profile: ModelProfile = self._detection_profile()
        library: ResultLibrary = ResultLibrary()
        self._record_detection(library, profile, image_path)
        image_path.parent.rename(tmp_path / "unplugged")
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        (tmp_path / "unplugged").rename(image_path.parent)
        assert FrameKey(image_path) in ResultsStore(tmp_path / "data").load().catalog_of(profile)

    def test_result_of_media_changed_before_the_save_is_dropped(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "picture.png"
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        profile: ModelProfile = self._detection_profile()
        library: ResultLibrary = ResultLibrary()
        self._record_detection(library, profile, image_path)
        _ = cv2.imwrite(str(image_path), np.zeros((32, 48, 3), dtype=np.uint8))
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        assert FrameKey(image_path) not in ResultsStore(tmp_path / "data").load().catalog_of(profile)

    def test_media_changed_while_unreachable_keeps_its_new_result(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "drive" / "picture.png"
        image_path.parent.mkdir()
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        profile: ModelProfile = self._detection_profile()
        library: ResultLibrary = ResultLibrary()
        self._record_detection(library, profile, image_path)
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        image_path.parent.rename(tmp_path / "unplugged")
        restored: ResultLibrary = store.load()
        (tmp_path / "unplugged").rename(image_path.parent)
        _ = cv2.imwrite(str(image_path), np.zeros((32, 48, 3), dtype=np.uint8))
        self._record_detection(restored, profile, image_path)
        store.write(store.snapshot(restored))
        assert FrameKey(image_path) in ResultsStore(tmp_path / "data").load().catalog_of(profile)

    def test_damaged_part_is_left_out(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "picture.png"
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        library: ResultLibrary = ResultLibrary()
        profile: ModelProfile = self._detection_profile()
        self._record_detection(library, profile, image_path)
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        reported_count: int = 0
        part_path: Path = next(store.path.rglob("*.ovirresults"))
        intact: bytes = part_path.read_bytes()
        compressed_start: int = 30 + len(ResultsArchive.MANIFEST_NAME)
        for position in range(compressed_start, intact.index(b"PK\x01\x02")):
            damaged: bytearray = bytearray(intact)
            damaged[position] ^= 0xFF
            _ = part_path.write_bytes(damaged)
            damaged_store: ResultsStore = ResultsStore(tmp_path / "data")
            restored: ResultLibrary = damaged_store.load()
            if damaged_store.set_aside_parts is None:
                # Damage behind the last compressed character leaves the content whole.
                assert FrameKey(image_path) in restored.catalog_of(profile)
            else:
                assert FrameKey(image_path) not in restored.catalog_of(profile)
                assert not part_path.exists()
                reported_count += 1
        assert reported_count > 0

    def test_unreadable_results_archive_is_set_aside(self, tmp_path: Path) -> None:
        store: ResultsStore = ResultsStore(tmp_path / "data")
        archive_path: Path = tmp_path / "data" / ResultsStore.EARLIER_FILE_NAME
        archive_path.parent.mkdir()
        _ = archive_path.write_bytes(b"not a zip file")
        kept_path: Path = store.set_aside()
        assert not archive_path.exists()
        assert kept_path.read_bytes() == b"not a zip file"

    def test_unreadable_results_folder_is_set_aside(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "picture.png"
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        library: ResultLibrary = ResultLibrary()
        self._record_detection(library, self._detection_profile(), image_path)
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        _ = (store.path / "profiles.json").write_text("{", "utf-8")
        with pytest.raises(ValueError, match=r"profiles\.json"):
            _ = ResultsStore(tmp_path / "data").load()
        kept_path: Path = ResultsStore(tmp_path / "data").set_aside()
        assert not store.path.exists()
        assert (kept_path / "profiles.json").read_text("utf-8") == "{"

    @staticmethod
    def _converted(library: ResultLibrary) -> list[JsonValue]:
        converted: list[JsonValue] = [ResultsManifestWriter.index_of(library.profiles)]
        for profile in library.profiles:
            catalog: ResultCatalog = library.catalog_of(profile)
            pictures: list[tuple[FrameKey, StoredResult]] = sorted(
                ((frame_key, stored) for frame_key in catalog.frame_keys if (stored := catalog.stored_of(frame_key))),
                key=lambda picture: picture[0].sort_key(),
            )
            manifest, mask_bits = ResultsManifestWriter().convert(pictures)
            converted.append({"manifest": manifest, "masks": [bits.tolist() for bits in mask_bits]})
        return converted

    @staticmethod
    def _detection_profile() -> ModelProfile:
        return ModelProfile(
            task=RecognitionTask.DETECTION,
            backend="owlv2",
            model_name="base",
            weights_path="weights",
            device="cpu",
            precision="fp32",
            options=(),
        )

    @classmethod
    def _record_detection(cls, library: ResultLibrary, profile: ModelProfile, image_path: Path) -> None:
        library.record(
            profile,
            FrameKey(image_path),
            cls._detection_result(),
            PromptSignature(()),
            MediaStamp.from_path(image_path),
        )

    @staticmethod
    def _detection_result() -> FrameResult:
        return FrameResult(
            task=RecognitionTask.DETECTION,
            image_size=ImageSize(24, 16),
            instances=(RecognizedInstance("car", "car", 0.8, PixelBox(3.0, 2.0, 9.0, 8.0), None),),
        )

    def test_classifications_are_scored_again_from_their_stored_logits(self, tmp_path: Path) -> None:
        image_path: Path = tmp_path / "picture.png"
        _ = cv2.imwrite(str(image_path), np.zeros((16, 24, 3), dtype=np.uint8))
        profile: ModelProfile = ModelProfile(
            task=RecognitionTask.CLASSIFICATION,
            backend="clip",
            model_name="ViT-B-32",
            weights_path="weights",
            device="cpu",
            precision="fp32",
            options=(ProfileOption("Pooling", "cls"),),
        )
        logits: ClassifierLogits = ClassifierLogits(
            layout=LogitLayout(
                class_names=("dog", "cat"),
                prompt_labels=("dog", "cat"),
                embeddings=(
                    EmbeddingLabel(0, 0, "{}"),
                    EmbeddingLabel(0, 0, "a photo of a {}."),
                    EmbeddingLabel(1, None, None),
                ),
                logit_scale=100.0,
                logit_bias=0.0,
            ),
            values=np.array([0.0, 4.0, 3.0]),
        )
        result: FrameResult = FrameResult(
            task=RecognitionTask.CLASSIFICATION,
            image_size=ImageSize(24, 16),
            class_scores=(ClassScore("dog", 0.5, 0.0, "dog", 0.0, "{}"), ClassScore("cat", 0.5, 0.0, "cat", 0.0, "{}")),
            native_label_mode=LabelMode.SINGLE_LABEL,
            embedding_logits=logits,
        )
        signature: PromptSignature = PromptSignature(
            (
                QueriedClass(name="dog", phrases=frozenset({"dog"}), reference_boxes=frozenset()),
                QueriedClass(name="cat", phrases=frozenset({"cat"}), reference_boxes=frozenset()),
            )
        )
        library: ResultLibrary = ResultLibrary()
        library.apply_aggregation(self._similarity_aggregation(AggregationMethod.MAX))
        library.record(profile, FrameKey(image_path), result, signature, MediaStamp.from_path(image_path))
        library.catalog_of(profile).set_accepted(FrameKey(image_path), [1], False)
        store: ResultsStore = ResultsStore(tmp_path / "data")
        store.write(store.snapshot(library))
        read_back: ResultLibrary = store.load()
        read_back.apply_aggregation(self._similarity_aggregation(AggregationMethod.MIN))
        stored = read_back.catalog_of(profile).stored_of(FrameKey(image_path))
        assert stored is not None
        assert stored.rejected_indices == frozenset({1})
        dog, cat = stored.result.class_scores
        assert (dog.logit, dog.matched_template, cat.logit) == (0.0, "a photo of a {}.", 3.0)
        assert (cat.matched_prompt, cat.matched_template) == (None, None)
        assert cat.score > dog.score

    @staticmethod
    def _similarity_aggregation(method: AggregationMethod) -> PromptAggregation:
        return PromptAggregation(
            (
                AggregationStep(AggregationUnit.TEMPLATE, AggregationTiming.SIMILARITY, method),
                AggregationStep(AggregationUnit.PROMPT, AggregationTiming.SIMILARITY, AggregationMethod.MAX),
            )
        )
