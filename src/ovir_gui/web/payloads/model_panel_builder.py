from dataclasses import asdict

from open_vocabulary_classification import AggregationMethod, PromptAggregation

from ...data_types import JsonObject, JsonValue
from ...inference import (
    BackendTraits,
    BenchmarkCatalog,
    ClassificationModel,
    ComputeDevice,
    ComputePrecision,
    DeviceAvailability,
    LicenseConsent,
    LicensedDependency,
    ModelBenchmark,
    ModelRegistry,
    ModelSelection,
    ModelSelector,
    ModelSetup,
    OverrideLimits,
    RecognitionModel,
    SegmentationTarget,
    SegmentationUsage,
    ThresholdControls,
)
from ...prompting import PromptMode, QueryKind
from ...results import RecognitionTask
from ...workspace import Workspace


class ModelPanelBuilder:
    """
    JSON document of the model settings.

    It holds the presets of every model family of the current task, the chosen model with its overrides, the devices and
    precisions this machine runs, and the licenses of optional modules. Each preset carries what it takes and, for
    listed detection checkpoints, its accuracy and compute.

    Drawings are offered whenever some preset of the task reads them, whatever the chosen model, so the user draws
    the queries of a class once and every model reads those it takes.
    """

    def __init__(self, benchmarks: BenchmarkCatalog) -> None:
        """
        Show the benchmarks of a catalog with the presets.

        Parameters
        ----------
        benchmarks : BenchmarkCatalog
            Accuracy and compute of the detection checkpoints.
        """
        self._benchmarks: BenchmarkCatalog = benchmarks

    def model(self, workspace: Workspace) -> JsonObject:
        """
        Model settings of the current task.

        Parameters
        ----------
        workspace : Workspace
            Workspace of the server.

        Returns
        -------
        JsonObject
            Families with their presets, how a segmentation model is used, the drawings of the task and whether the
            chosen model reads each, what the chosen model takes, the text templates in use and saved, devices,
            precisions, the minutes without inference before the model is unloaded with their choices, box detectors,
            licenses and the current selection.
        """
        selector: ModelSelector = workspace.models.model_selector
        selection: ModelSelection = workspace.models.setup.as_selection()
        model: RecognitionModel = workspace.models.current_model()
        task: RecognitionTask = workspace.task
        models_by_family: dict[str, tuple[tuple[RecognitionModel, ...], ...]] = {
            family: tuple(
                tuple(
                    selector.base_model(task, backend, preset_name)
                    for backend in selector.backends_running(task, family, preset_name)
                )
                for preset_name in selector.preset_names_of(task, family)
            )
            for family in selector.families_of(task)
        }
        offered_kinds: frozenset[QueryKind] = frozenset(
            kind
            for family_models in models_by_family.values()
            for usage_models in family_models
            for usage_model in usage_models
            for kind in usage_model.supported_query_kinds
        )
        families: list[JsonValue] = [
            {"value": family, "presets": [self._preset_entry(usage_models) for usage_models in family_models]}
            for family, family_models in models_by_family.items()
        ]
        traits: BackendTraits = ModelRegistry.traits_of(task, selection.backend)
        availability: DeviceAvailability = selector.device_availability
        text_templates: tuple[str, ...] | None = model.text_templates
        aggregation: PromptAggregation | None = model.aggregation
        return {
            "families": families,
            "family": selector.family_of(task, selection.backend),
            "usage": self._usage(workspace),
            "prompt_mode": model.prompt_mode.value,
            "image_poolings": list[JsonValue](traits.image_poolings),
            "is_box_prompted": traits.is_box_prompted,
            "drawing_kinds": [
                {"value": kind.value, "is_used": kind in model.supported_query_kinds}
                for kind in QueryKind
                if kind in offered_kinds and kind.is_drawn_on_picture
            ],
            "is_sequential": model.is_sequential,
            "is_point_supported": model.is_point_supported,
            "tuning": self._tuning(model.threshold_controls),
            "devices": [
                {"value": device.value, "is_available": availability.is_available(device)} for device in ComputeDevice
            ],
            "precisions": [
                {
                    "value": precision.value,
                    "label": precision.short_name,
                    "is_available": precision in model.supported_precisions
                    and availability.is_precision_supported(selection.device, precision),
                }
                for precision in ComputePrecision
            ],
            "picture_long_side_range": [
                OverrideLimits.PICTURE_LONG_SIDE_MINIMUM,
                OverrideLimits.PICTURE_LONG_SIDE_MAXIMUM,
            ],
            "idle_unload_minutes": workspace.jobs.idle_unload_minutes,
            "idle_unload_choices": list[JsonValue](workspace.jobs.IDLE_MINUTE_CHOICES),
            "box_detectors": [
                self._box_detector_entry(label, selector.box_detector_model(label))
                for label in selector.box_detector_labels_of(task)
            ],
            "licenses": self._license_entries(workspace.models.license_consent),
            "selection": self._selection(selection),
            "is_image_prompt_supported": workspace.models.is_image_prompt_supported(),
            "text_templates": None if text_templates is None else list[JsonValue](text_templates),
            "saved_templates": list[JsonValue](workspace.text_templates.templates),
            "aggregation": None if aggregation is None else self._steps(aggregation),
            "default_aggregation": None if aggregation is None else self._steps(PromptAggregation()),
            "score_activation": None if model.score_activation is None else model.score_activation.value,
            "aggregation_methods": [
                {"value": method.value, "title": ClassificationModel.method_title_of(method)}
                for method in AggregationMethod
            ],
            "weights_path": model.weights_path,
            "description": model.usage_description,
            "benchmark_phrase_count": self._benchmarks.phrase_count,
        }

    @staticmethod
    def _usage(workspace: Workspace) -> JsonValue:
        usage: SegmentationUsage | None = workspace.models.usage
        if usage is None:
            return None
        selector: ModelSelector = workspace.models.model_selector
        setup: ModelSetup = workspace.models.setup
        available: dict[SegmentationUsage, str] = selector.usages_of(
            selector.family_of(setup.task, setup.backend), setup.preset_name
        )
        return {
            "target": usage.target.value,
            "is_tracking": usage.is_tracking,
            "targets": [
                {
                    "value": target.value,
                    "title": target.title,
                    "is_available": SegmentationUsage(target, is_tracking=False) in available,
                }
                for target in SegmentationTarget
            ],
            "is_tracking_available": workspace.models.is_tracking_available,
        }

    def _preset_entry(self, usage_models: tuple[RecognitionModel, ...]) -> JsonObject:
        model: RecognitionModel = usage_models[0]
        benchmark: ModelBenchmark | None = self._benchmarks.benchmark_of(model.weights_path)
        return {
            "name": model.preset.name,
            "label": model.preset.label,
            "licenses": self._licenses_of(model),
            "weights_path": model.weights_path,
            "query_kinds": list[JsonValue](
                sorted({kind.value for usage_model in usage_models for kind in usage_model.supported_query_kinds})
            ),
            "is_everything_supported": any(
                usage_model.prompt_mode is PromptMode.AUTOMATIC for usage_model in usage_models
            ),
            "is_tracking_supported": any(usage_model.is_sequential for usage_model in usage_models),
            "benchmark": None if benchmark is None else self._benchmark_entry(benchmark),
        }

    @staticmethod
    def _benchmark_entry(benchmark: ModelBenchmark) -> JsonObject:
        return {
            "lvis_ap": benchmark.lvis_ap,
            "lvis_split": None if benchmark.lvis_split is None else benchmark.lvis_split.value,
            "is_lvis_zero_shot": benchmark.is_lvis_zero_shot,
            "gflops": benchmark.gflops,
        }

    @staticmethod
    def _tuning(controls: ThresholdControls) -> JsonObject:
        return {
            "confidence_label": controls.confidence_label,
            "is_nms_shown": controls.is_nms_shown,
            "is_minimum_confidence_shown": controls.is_minimum_confidence_shown,
        }

    def _box_detector_entry(self, label: str, model: RecognitionModel) -> JsonObject:
        return {"label": label, "licenses": self._licenses_of(model), "weights_path": model.weights_path}

    @staticmethod
    def _licenses_of(model: RecognitionModel) -> list[JsonValue]:
        return [dependency.value for dependency in sorted(model.licensed_dependencies, key=lambda entry: entry.value)]

    @staticmethod
    def _license_entries(consent: LicenseConsent) -> list[JsonValue]:
        return [
            {
                "value": dependency.value,
                "title": dependency.title,
                "license_name": dependency.license_name,
                "license_url": dependency.license_url,
                "notice": dependency.notice,
                "install_command": dependency.install_command,
                "is_installed": dependency.is_installed,
                "is_accepted": consent.is_accepted(dependency),
            }
            for dependency in LicensedDependency
        ]

    @staticmethod
    def _selection(selection: ModelSelection) -> JsonObject:
        return {
            "backend": selection.backend,
            "preset_name": selection.preset_name,
            "device": selection.device.value,
            "precision": selection.precision.value,
            "confidence_threshold": selection.confidence_threshold,
            "nms_iou_threshold": selection.nms_iou_threshold,
            "image_pooling": selection.image_pooling,
            "box_detector_label": selection.box_detector_label,
            "tiling_grid_sizes": list[JsonValue](selection.tiling_grid_sizes),
            "text_templates": None if selection.text_templates is None else list[JsonValue](selection.text_templates),
            "aggregation": None if selection.aggregation is None else ModelPanelBuilder._steps(selection.aggregation),
            "batch_size": selection.batch_size,
            "picture_long_side_limit": selection.picture_long_side_limit,
        }

    @staticmethod
    def _steps(aggregation: PromptAggregation) -> JsonValue:
        return [dict[str, JsonValue](asdict(step)) for step in aggregation.steps]
