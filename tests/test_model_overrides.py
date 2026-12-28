from dataclasses import replace

import pytest
from open_vocabulary_classification import (
    AggregationMethod,
    AggregationStep,
    AggregationTiming,
    AggregationUnit,
    PromptAggregation,
)

from ovir_gui.inference import (
    ClassificationOverrides,
    ComputeDevice,
    ComputePrecision,
    DetectionOverrides,
    DeviceAvailability,
    MaskGenerationOverrides,
    ModelSelection,
    ModelSelector,
    ModelSetup,
    ObjectTrackingOverrides,
    PresetCatalog,
    RecognitionModel,
    SegmentationOverrides,
)
from ovir_gui.results import RecognitionTask


@pytest.fixture(scope="module")
def selector() -> ModelSelector:
    return ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect())


class TestModelOverrides:
    """
    A flat selection keeps only the values its kind of model reads, and writes them back into the same flat fields.
    """

    def test_values_of_other_kinds_are_dropped(self, selector: ModelSelector) -> None:
        selection: ModelSelection = ModelSelection(
            task=RecognitionTask.DETECTION,
            backend="grounding_dino",
            preset_name="original_tiny",
            device=ComputeDevice.CPU,
            precision=ComputePrecision.FLOAT32,
            confidence_threshold=0.25,
            nms_iou_threshold=0.5,
            image_pooling="cls",
            box_detector_label="owl_vit/v2_base_patch16",
            tiling_grid_sizes=(2,),
            text_templates=("a photo of {}",),
            batch_size=2,
        )
        setup: ModelSetup = selector.setup_of(selection)
        assert setup.overrides == DetectionOverrides(nms_iou_threshold=0.5, batch_size=2)
        assert setup.as_selection() == ModelSelection(
            task=RecognitionTask.DETECTION,
            backend="grounding_dino",
            preset_name="original_tiny",
            device=ComputeDevice.CPU,
            precision=ComputePrecision.FLOAT32,
            nms_iou_threshold=0.5,
            batch_size=2,
        )

    def test_values_are_written_into_their_flat_fields(self) -> None:
        empty: ModelSelection = ModelSelection(
            task=RecognitionTask.SEGMENTATION,
            backend="mask_generation/sam2",
            preset_name="hiera_tiny",
            device=ComputeDevice.CPU,
            precision=ComputePrecision.FLOAT32,
        )
        assert MaskGenerationOverrides(predicted_iou_threshold=0.8, nms_iou_threshold=0.6).written_into(
            empty
        ) == replace(empty, confidence_threshold=0.8, nms_iou_threshold=0.6)
        assert ObjectTrackingOverrides(minimum_presence=0.3).written_into(empty) == replace(
            empty, confidence_threshold=0.3
        )

    def test_box_detector_is_cleared_unless_boxes_are_masked(self, selector: ModelSelector) -> None:
        selection: ModelSelection = replace(
            selector.preset_setup(RecognitionTask.SEGMENTATION, "sam3", "original").as_selection(),
            box_detector_label="owl_vit/v2_base_patch16",
        )
        setup: ModelSetup = selector.setup_of(selection)
        assert setup.overrides == SegmentationOverrides(
            nms_iou_threshold=selection.nms_iou_threshold, batch_size=selection.batch_size
        )

    def test_pooling_must_be_offered(self, selector: ModelSelector) -> None:
        selection: ModelSelection = replace(
            selector.preset_setup(RecognitionTask.CLASSIFICATION, "clip", "openai_vit_b32").as_selection(),
            image_pooling="unknown",
        )
        with pytest.raises(ValueError, match="poolings"):
            _ = selector.setup_of(selection)

    def test_overrides_of_another_kind_are_refused(self, selector: ModelSelector) -> None:
        setup: ModelSetup = selector.preset_setup(RecognitionTask.DETECTION, "grounding_dino", "original_tiny")
        model: RecognitionModel = selector.base_model(RecognitionTask.DETECTION, "grounding_dino", "original_tiny")
        with pytest.raises(TypeError, match="DetectionOverrides"):
            _ = model.customized(replace(setup, overrides=ClassificationOverrides()), selector.box_detector_model)

    def test_another_classifier_keeps_the_aggregation(self) -> None:
        aggregation: PromptAggregation = PromptAggregation(
            (AggregationStep(AggregationUnit.TEMPLATE_AND_PROMPT, AggregationTiming.SIMILARITY, AggregationMethod.MAX),)
        )
        previous: ClassificationOverrides = ClassificationOverrides(aggregation=aggregation, batch_size=4)
        chosen: ClassificationOverrides = ClassificationOverrides(batch_size=8)
        assert chosen.carried_over(previous) == ClassificationOverrides(aggregation=aggregation, batch_size=8)
        assert DetectionOverrides(batch_size=2).carried_over(previous) == DetectionOverrides(batch_size=2)

    def test_models_running_one_picture_at_a_time_take_no_batch_size(self) -> None:
        assert ObjectTrackingOverrides().with_batch_size(8).batch_size is None
