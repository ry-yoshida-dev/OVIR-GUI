from dataclasses import replace

import pytest
from open_vocabulary_detector import DetectorSettings

from ovir_gui.inference import (
    ComputePrecision,
    DetectionModel,
    DeviceAvailability,
    ModelPreset,
    ModelRegistry,
    ModelSelection,
    ModelSelector,
    ModelSetup,
    PresetCatalog,
    RecognitionModel,
    SegmentationMode,
    SegmentationModel,
)
from ovir_gui.prompting import PromptMode, QueryKind
from ovir_gui.results import RecognitionTask

CATALOG: PresetCatalog = PresetCatalog.from_packages()


class TestModelPresets:
    """
    Every preset shipped with the model libraries is read into the settings of the library it belongs to.
    """

    def test_every_task_has_presets(self) -> None:
        assert {preset.task for preset in CATALOG.presets} == set(RecognitionTask)

    def test_every_segmentation_mode_has_presets(self) -> None:
        modes: set[SegmentationMode] = {
            SegmentationMode.of_backend(backend) for backend in CATALOG.backends_of(RecognitionTask.SEGMENTATION)
        }
        assert modes == set(SegmentationMode)

    @pytest.mark.parametrize("preset", CATALOG.presets, ids=lambda preset: preset.label)
    def test_preset_is_read(self, preset: ModelPreset) -> None:
        model: RecognitionModel = ModelRegistry.read_preset(preset)
        assert model.precision in model.supported_precisions
        assert model.loading_signature()
        assert model.as_setup().backend == preset.backend

    @pytest.mark.parametrize("preset", CATALOG.presets, ids=lambda preset: preset.label)
    def test_setup_survives_its_flat_form(self, preset: ModelPreset) -> None:
        model: RecognitionModel = ModelRegistry.read_preset(preset)
        setup: ModelSetup = model.as_setup()
        assert type(setup.overrides) is model.OVERRIDES
        assert model.setup_of(setup.as_selection()) == setup

    @pytest.mark.parametrize("preset", CATALOG.presets, ids=lambda preset: preset.label)
    def test_registry_reads_preset_with_class_of_its_task_and_mode(self, preset: ModelPreset) -> None:
        model_class: type[RecognitionModel] = ModelRegistry.model_class_of(preset.task, preset.backend)
        assert model_class.TASK is preset.task
        assert type(ModelRegistry.read_preset(preset)) is model_class

    def test_registry_has_one_class_per_task_and_mode(self) -> None:
        model_classes: list[type[RecognitionModel]] = list(ModelRegistry.MODEL_CLASSES.values())
        assert len(set(model_classes)) == len(model_classes) == 2 + len(SegmentationMode)

    def test_preset_of_another_backend_is_refused(self) -> None:
        preset: ModelPreset = CATALOG.presets_of(RecognitionTask.DETECTION, "grounding_dino")[0]
        with pytest.raises(ValueError, match="preset declares backend grounding_dino"):
            DetectionModel.from_preset(replace(preset, backend="owlv2"))

    @pytest.mark.parametrize(
        "preset",
        [preset for preset in CATALOG.presets if preset.task is RecognitionTask.SEGMENTATION],
        ids=lambda preset: preset.label,
    )
    def test_segmentation_mode_decides_prompting(self, preset: ModelPreset) -> None:
        model: RecognitionModel = ModelRegistry.read_preset(preset)
        mode: SegmentationMode = SegmentationMode.of_backend(preset.backend)
        assert model.prompt_mode is mode.prompt_mode
        assert model.is_sequential is mode.is_sequential
        assert model.profile().is_sequential is mode.is_sequential
        if mode.prompt_mode is PromptMode.AUTOMATIC:
            assert not model.supported_query_kinds

    @pytest.mark.parametrize(
        "backend", ["sam3", f"{SegmentationMode.CONCEPT_TRACKING.backend_prefix}sam3"], ids=lambda backend: backend
    )
    def test_sam3_concepts_take_reference_images(self, backend: str) -> None:
        for preset in CATALOG.presets_of(RecognitionTask.SEGMENTATION, backend):
            model: RecognitionModel = ModelRegistry.read_preset(preset)
            assert {QueryKind.TEXT, QueryKind.VISUAL} <= model.supported_query_kinds

    @pytest.mark.parametrize(
        "preset", CATALOG.presets_of(RecognitionTask.SEGMENTATION, "sam3"), ids=lambda preset: preset.label
    )
    @pytest.mark.parametrize("precision", list(ComputePrecision), ids=lambda precision: precision.value)
    def test_segmentation_precision_is_applied(self, preset: ModelPreset, precision: ComputePrecision) -> None:
        model: SegmentationModel = SegmentationModel.from_preset(preset)
        selector: ModelSelector = ModelSelector(CATALOG, DeviceAvailability.detect())
        customized: SegmentationModel = model.customized(
            replace(model.as_setup(), precision=precision), selector.box_detector_model
        )
        assert customized.precision is precision
        assert customized.settings.execution.precision.value == precision.value

    @pytest.mark.parametrize(
        "preset",
        [preset for preset in CATALOG.presets if preset.task is RecognitionTask.DETECTION],
        ids=lambda preset: preset.label,
    )
    def test_detection_precision_is_applied(self, preset: ModelPreset) -> None:
        model: DetectionModel = DetectionModel.from_preset(preset)
        selector: ModelSelector = ModelSelector(CATALOG, DeviceAvailability.detect())
        for precision in model.supported_precisions:
            customized: DetectionModel = model.customized(
                replace(model.as_setup(), precision=precision), selector.box_detector_model
            )
            assert customized.precision is precision
            assert customized.settings.execution.precision.value == precision.value

    @pytest.mark.parametrize("backend", ["yolo_world", "yoloe"])
    def test_ultralytics_detectors_offer_no_bfloat16(self, backend: str) -> None:
        for preset in CATALOG.presets_of(RecognitionTask.DETECTION, backend):
            assert ComputePrecision.BFLOAT16 not in DetectionModel.from_preset(preset).supported_precisions

    @pytest.mark.parametrize(
        ("box_backend", "expected"),
        [("grounding_dino", ComputePrecision.BFLOAT16), ("yoloe", ComputePrecision.FLOAT32)],
    )
    def test_box_detector_falls_back_to_a_precision_of_its_family(
        self, box_backend: str, expected: ComputePrecision
    ) -> None:
        selector: ModelSelector = ModelSelector(CATALOG, DeviceAvailability.detect())
        model: SegmentationModel = SegmentationModel.from_preset(
            CATALOG.presets_of(RecognitionTask.SEGMENTATION, "sam")[0]
        )
        box_preset: ModelPreset = CATALOG.presets_of(RecognitionTask.DETECTION, box_backend)[0]
        customized: SegmentationModel = model.customized(
            replace(
                model.as_setup(),
                precision=ComputePrecision.BFLOAT16,
                overrides=replace(model.overrides, box_detector_label=box_preset.label),
            ),
            selector.box_detector_model,
        )
        box_detector: DetectorSettings | None = customized.settings.box_detector
        assert box_detector is not None
        assert box_detector.execution.precision.value == expected.value

    @pytest.mark.parametrize("preset", CATALOG.presets, ids=lambda preset: preset.label)
    def test_batch_size_is_applied_without_changing_profile(self, preset: ModelPreset) -> None:
        selector: ModelSelector = ModelSelector(CATALOG, DeviceAvailability.detect())
        base: RecognitionModel = ModelRegistry.read_preset(preset)
        setup: ModelSetup = base.as_setup()
        if setup.overrides.batch_size is None:
            assert base.batch_size == 1
            return
        customized: RecognitionModel = selector.model_of(replace(setup, overrides=setup.overrides.with_batch_size(1)))
        assert customized.batch_size == 1
        assert customized.overrides.batch_size == 1
        assert customized.profile() == selector.model_of(setup).profile()

    def test_picture_long_side_limit_tells_results_apart(self) -> None:
        selector: ModelSelector = ModelSelector(CATALOG, DeviceAvailability.detect())
        setup: ModelSetup = ModelRegistry.read_preset(CATALOG.presets[0]).as_setup()
        full: RecognitionModel = selector.model_of(setup)
        shrunk: RecognitionModel = selector.model_of(replace(setup, picture_long_side_limit=2048))
        assert full.profile() == ModelRegistry.read_preset(CATALOG.presets[0]).profile()
        assert shrunk.profile() != full.profile()
        assert shrunk.profile().options_text.endswith("Size ≤2048px")
        assert shrunk.loading_signature() == full.loading_signature()

    @pytest.mark.parametrize("batch_size", [0, 3, 6])
    def test_batch_size_must_be_power_of_two(self, batch_size: int) -> None:
        selection: ModelSelection = ModelRegistry.read_preset(CATALOG.presets[0]).as_setup().as_selection()
        with pytest.raises(ValueError, match="power of two"):
            _ = replace(selection, batch_size=batch_size)
        setup: ModelSetup = ModelRegistry.read_preset(CATALOG.presets[0]).as_setup()
        with pytest.raises(ValueError, match="power of two"):
            _ = setup.overrides.with_batch_size(batch_size)

    @pytest.mark.parametrize("preset", CATALOG.presets, ids=lambda preset: preset.label)
    def test_missing_batch_size_is_filled_with_preset_value(self, preset: ModelPreset) -> None:
        selector: ModelSelector = ModelSelector(CATALOG, DeviceAvailability.detect())
        setup: ModelSetup = ModelRegistry.read_preset(preset).as_setup()
        validated: ModelSetup = selector.validated(replace(setup, overrides=setup.overrides.with_batch_size(None)))
        assert validated.overrides.batch_size == setup.overrides.batch_size
