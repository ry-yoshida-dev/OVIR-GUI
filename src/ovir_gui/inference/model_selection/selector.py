from collections.abc import Mapping
from dataclasses import replace
from typing import ClassVar

from ...results import RecognitionTask
from ..compute.device import ComputeDevice
from ..compute.device_availability import DeviceAvailability
from ..compute.precision import ComputePrecision
from ..models.classification.recognition_model import ClassificationModel
from ..models.concept_tracking.recognition_model import ConceptTrackingModel
from ..models.detection.recognition_model import DetectionModel
from ..models.mask_generation.recognition_model import MaskGenerationModel
from ..models.object_tracking.recognition_model import ObjectTrackingModel
from ..models.promptable_segmentation.recognition_model import PromptableSegmentationModel
from ..models.recognition_model import RecognitionModel
from ..models.segmentation.recognition_model import SegmentationModel
from ..presets.backend_traits import BackendTraits
from ..presets.catalog import PresetCatalog
from ..presets.model import ModelPreset
from ..presets.reference import PresetReference
from ..presets.segmentation_mode import SegmentationMode
from ..presets.segmentation_target import SegmentationTarget
from ..presets.segmentation_usage import SegmentationUsage
from ..presets.selection import ModelSelection


class ModelSelector:
    """
    Presets that can be chosen for every task, and the model of a chosen preset with its overrides applied.

    Choosing a preset fills every override with the preset values. A device missing on this machine falls back to
    ``ComputeDevice.AUTO``, and a precision the device or library cannot run falls back to float32. Preset files are
    read once and remembered.

    Segmentation presets loading the same weights are offered as one model of a family, whose ``SegmentationUsage``
    decides the preset that runs. A model reading the class queries also segments, or follows, the objects marked on
    the pictures with the preset of its family reading marks, so that preset is never chosen next to it, and a
    selection of it is moved to the model reading both.
    """

    PREFERRED_PRESETS: ClassVar[Mapping[RecognitionTask, PresetReference]] = {
        RecognitionTask.CLASSIFICATION: PresetReference(RecognitionTask.CLASSIFICATION, "clip", "openai_vit_b32"),
        RecognitionTask.DETECTION: PresetReference(RecognitionTask.DETECTION, "grounding_dino", "original_tiny"),
        RecognitionTask.SEGMENTATION: PresetReference(RecognitionTask.SEGMENTATION, "sam2", "hiera_tiny"),
    }

    def __init__(self, catalog: PresetCatalog, device_availability: DeviceAvailability) -> None:
        """
        Offer the presets of a catalog on this machine.

        Parameters
        ----------
        catalog : PresetCatalog
            Presets to choose from.
        device_availability : DeviceAvailability
            GPU backends of this machine.
        """
        self._catalog: PresetCatalog = catalog
        self._device_availability: DeviceAvailability = device_availability
        self._base_models: dict[PresetReference, RecognitionModel] = {}

    @property
    def catalog(self) -> PresetCatalog:
        """
        Presets to choose from.

        Returns
        -------
        PresetCatalog
            Catalog given at construction.
        """
        return self._catalog

    @property
    def device_availability(self) -> DeviceAvailability:
        """
        GPU backends of this machine.

        Returns
        -------
        DeviceAvailability
            Availability given at construction.
        """
        return self._device_availability

    @property
    def tasks(self) -> tuple[RecognitionTask, ...]:
        """
        Tasks with at least one preset.

        Returns
        -------
        tuple[RecognitionTask, ...]
            Tasks in declaration order.
        """
        return self._catalog.tasks

    def families_of(self, task: RecognitionTask) -> tuple[str, ...]:
        """
        Model families of a task.

        Parameters
        ----------
        task : RecognitionTask
            Task to look up.

        Returns
        -------
        tuple[str, ...]
            Families in catalog order; the backends themselves for classification and detection.
        """
        return tuple(dict.fromkeys(self.family_of(task, backend) for backend in self._catalog.backends_of(task)))

    @staticmethod
    def family_of(task: RecognitionTask, backend: str) -> str:
        """
        Model family of a backend.

        Parameters
        ----------
        task : RecognitionTask
            Task of the backend.
        backend : str
            Backend of a preset.

        Returns
        -------
        str
            Family shared by the segmentation backends running the same weights; the backend itself for the other
            tasks.
        """
        match task:
            case RecognitionTask.SEGMENTATION:
                return SegmentationUsage.family_of(backend)
            case RecognitionTask.CLASSIFICATION | RecognitionTask.DETECTION:
                return backend

    def usages_of(self, family: str, preset_name: str) -> dict[SegmentationUsage, str]:
        """
        Ways a segmentation model can be used.

        Parameters
        ----------
        family : str
            Model family.
        preset_name : str
            Preset name within the family.

        Returns
        -------
        dict[SegmentationUsage, str]
            Backend running each usage the library ships a preset for, the plain usage first.
        """
        usages: dict[SegmentationUsage, str] = {}
        for target in SegmentationTarget:
            for is_tracking in (False, True):
                usage: SegmentationUsage = SegmentationUsage(target, is_tracking)
                backend: str | None = next(
                    (
                        candidate
                        for candidate in usage.backends_of(family)
                        if self._has_preset(RecognitionTask.SEGMENTATION, candidate, preset_name)
                    ),
                    None,
                )
                if backend is not None:
                    usages[usage] = backend
        return usages

    def backends_running(self, task: RecognitionTask, family: str, preset_name: str) -> tuple[str, ...]:
        """
        Backends running a model in each way it can be used.

        Parameters
        ----------
        task : RecognitionTask
            Task of the model.
        family : str
            Model family.
        preset_name : str
            Preset name within the family.

        Returns
        -------
        tuple[str, ...]
            One backend per usage for segmentation, the family itself for the other tasks.
        """
        match task:
            case RecognitionTask.SEGMENTATION:
                return tuple(self.usages_of(family, preset_name).values())
            case RecognitionTask.CLASSIFICATION | RecognitionTask.DETECTION:
                return (family,)

    def closest_backend(
        self, task: RecognitionTask, family: str, preset_name: str, usage: SegmentationUsage | None
    ) -> str:
        """
        Backend running a model as close as possible to a usage.

        Parameters
        ----------
        task : RecognitionTask
            Task of the model.
        family : str
            Model family.
        preset_name : str
            Preset name within the family.
        usage : SegmentationUsage | None
            Wanted usage of a segmentation model; ``None`` for the plain one.

        Returns
        -------
        str
            Backend of the usage, of its target without tracking when the model cannot track it, or else of the first
            usage of the model.

        Raises
        ------
        KeyError
            If no such model exists.
        """
        if task is not RecognitionTask.SEGMENTATION:
            return family
        usages: dict[SegmentationUsage, str] = self.usages_of(family, preset_name)
        if not usages:
            raise KeyError(f"no segmentation preset {family}/{preset_name}.")
        if usage is not None:
            for candidate in (usage, SegmentationUsage(usage.target, is_tracking=False)):
                if candidate in usages:
                    return usages[candidate]
        return next(iter(usages.values()))

    def _has_preset(self, task: RecognitionTask, backend: str, preset_name: str) -> bool:
        return any(preset.name == preset_name for preset in self._catalog.presets_of(task, backend))

    def preset_names_of(self, task: RecognitionTask, family: str) -> tuple[str, ...]:
        """
        Models of a family.

        Parameters
        ----------
        task : RecognitionTask
            Task of the family.
        family : str
            Model family.

        Returns
        -------
        tuple[str, ...]
            Preset names in catalog order, each once however many backends run it.
        """
        return tuple(
            dict.fromkeys(
                preset.name
                for backend in self._catalog.backends_of(task)
                if self.family_of(task, backend) == family
                for preset in self._catalog.presets_of(task, backend)
            )
        )

    @property
    def box_detector_labels(self) -> tuple[str, ...]:
        """
        Detection presets that can find the boxes a segmenter masks.

        Returns
        -------
        tuple[str, ...]
            ``"<backend>/<name>"`` of every detection preset.
        """
        return tuple(
            preset.label
            for backend in self._catalog.backends_of(RecognitionTask.DETECTION)
            for preset in self._catalog.presets_of(RecognitionTask.DETECTION, backend)
        )

    def box_detector_labels_of(self, task: RecognitionTask) -> tuple[str, ...]:
        """
        List the detection presets that can find the boxes a model of a task masks.

        Parameters
        ----------
        task : RecognitionTask
            Task of the model.

        Returns
        -------
        tuple[str, ...]
            ``box_detector_labels`` for segmentation, empty for the other tasks.
        """
        match task:
            case RecognitionTask.SEGMENTATION:
                return self.box_detector_labels
            case RecognitionTask.CLASSIFICATION | RecognitionTask.DETECTION:
                return ()

    @staticmethod
    def traits_of(task: RecognitionTask, backend: str) -> BackendTraits:
        """
        Options a backend offers, read from its name without loading a preset.

        Parameters
        ----------
        task : RecognitionTask
            Task of the backend.
        backend : str
            Model family.

        Returns
        -------
        BackendTraits
            Image poolings of a classifier, and whether a segmenter masks detector boxes.

        Raises
        ------
        ValueError
            If the backend is not a family of the task.
        """
        match task:
            case RecognitionTask.CLASSIFICATION:
                return BackendTraits(
                    image_poolings=ClassificationModel.image_poolings_of(backend),
                    is_box_prompted=False,
                )
            case RecognitionTask.DETECTION:
                return BackendTraits(image_poolings=(), is_box_prompted=False)
            case RecognitionTask.SEGMENTATION:
                return BackendTraits(
                    image_poolings=(),
                    is_box_prompted=SegmentationModel.is_box_prompted_backend(backend),
                )

    def default_selection(self, task: RecognitionTask) -> ModelSelection:
        """
        Preferred light preset of a task, or its first preset, with its own values.

        Parameters
        ----------
        task : RecognitionTask
            Task to choose a model for.

        Returns
        -------
        ModelSelection
            Selection of the preset.

        Raises
        ------
        KeyError
            If the task has no preset.
        """
        preferred: PresetReference | None = self.PREFERRED_PRESETS.get(task)
        if preferred is not None and self._has_preset(task, preferred.backend, preferred.preset_name):
            return self.selection_of(task, preferred.backend, preferred.preset_name)
        families: tuple[str, ...] = self.families_of(task)
        if not families:
            raise KeyError(f"no {task.value} presets are available.")
        preset_name: str = self.preset_names_of(task, families[0])[0]
        return self.selection_of(task, self.closest_backend(task, families[0], preset_name, None), preset_name)

    def selection_of(self, task: RecognitionTask, backend: str, preset_name: str) -> ModelSelection:
        """
        Fill the selection of a preset with the values of the preset.

        Parameters
        ----------
        task : RecognitionTask
            Task of the preset.
        backend : str
            Model family.
        preset_name : str
            Preset name.

        Returns
        -------
        ModelSelection
            Preset values runnable on this machine.

        Raises
        ------
        KeyError
            If no such preset exists.
        """
        selection: ModelSelection = self.base_model(task, backend, preset_name).as_selection()
        device: ComputeDevice = (
            selection.device if self._device_availability.is_available(selection.device) else ComputeDevice.AUTO
        )
        precision: ComputePrecision = (
            selection.precision
            if self._device_availability.is_precision_supported(device, selection.precision)
            else ComputePrecision.FLOAT32
        )
        return replace(selection, device=device, precision=precision)

    def validated(self, selection: ModelSelection) -> ModelSelection:
        """
        Fit a selection to this machine, clearing the options the model does not take.

        Parameters
        ----------
        selection : ModelSelection
            Requested selection.

        Returns
        -------
        ModelSelection
            ``selection`` with a precision the device or library cannot run replaced by float32, and the thresholds the
            class minimums take over and the batch size of models running one picture at a time cleared; a missing
            batch size is filled in with the preset's. A preset reading object marks only is replaced by the preset
            of its family also reading the class queries in the same usage.

        Raises
        ------
        KeyError
            If the preset or the box detector preset does not exist.
        ValueError
            If the device is not available or the pooling is not offered by the backend.
        """
        running_backend: str = self._backend_reading_classes(selection)
        if running_backend != selection.backend:
            moved: ModelSelection = self.selection_of(selection.task, running_backend, selection.preset_name)
            return self.validated(
                replace(
                    moved,
                    device=selection.device,
                    precision=selection.precision,
                    batch_size=moved.batch_size if selection.batch_size is None else selection.batch_size,
                )
            )
        base: RecognitionModel = self.base_model(selection.task, selection.backend, selection.preset_name)
        if not self._device_availability.is_available(selection.device):
            raise ValueError(f"The device {selection.device.value} is not available on this machine.")
        validated: ModelSelection = selection
        if selection.batch_size is None:
            validated = replace(validated, batch_size=base.as_selection().batch_size)
        if selection.precision not in base.supported_precisions or not self._device_availability.is_precision_supported(
            selection.device, selection.precision
        ):
            validated = replace(validated, precision=ComputePrecision.FLOAT32)
        return base.fitted(validated)

    def _backend_reading_classes(self, selection: ModelSelection) -> str:
        if selection.task is not RecognitionTask.SEGMENTATION:
            return selection.backend
        usages: dict[SegmentationUsage, str] = self.usages_of(
            SegmentationUsage.family_of(selection.backend), selection.preset_name
        )
        return usages.get(SegmentationUsage.of_backend(selection.backend), selection.backend)

    def model_of(self, selection: ModelSelection) -> RecognitionModel:
        """
        Model of the chosen preset with the overrides applied.

        Parameters
        ----------
        selection : ModelSelection
            Chosen preset and overrides.

        Returns
        -------
        RecognitionModel
            Model to recognize with.

        Raises
        ------
        KeyError
            If the preset or the box detector preset does not exist.
        TypeError
            If the box detector preset is not a detection preset.
        """
        base: RecognitionModel = self.base_model(selection.task, selection.backend, selection.preset_name)
        return base.customized(selection, self.box_detector_model)

    def base_model(self, task: RecognitionTask, backend: str, preset_name: str) -> RecognitionModel:
        """
        Model of a preset as written in its file.

        Parameters
        ----------
        task : RecognitionTask
            Task of the preset.
        backend : str
            Model family.
        preset_name : str
            Preset name.

        Returns
        -------
        RecognitionModel
            Model read from the preset, remembered for later calls; a segmentation model reading class queries also
            takes object marks through the preset of its family reading marks.

        Raises
        ------
        KeyError
            If no such preset exists.
        """
        key: PresetReference = PresetReference(task, backend, preset_name)
        cached: RecognitionModel | None = self._base_models.get(key)
        if cached is not None:
            return cached
        model: RecognitionModel = self.read_preset(self._catalog.preset(task, backend, preset_name))
        match model:
            case SegmentationModel():
                segmenter: RecognitionModel | None = self._mark_model_of(backend, preset_name)
                if isinstance(segmenter, PromptableSegmentationModel):
                    model = model.with_mark_model(segmenter)
            case ConceptTrackingModel():
                tracker: RecognitionModel | None = self._mark_model_of(backend, preset_name)
                if isinstance(tracker, ObjectTrackingModel):
                    model = model.with_mark_model(tracker)
            case _:
                pass
        self._base_models[key] = model
        return model

    def _mark_model_of(self, backend: str, preset_name: str) -> RecognitionModel | None:
        task: RecognitionTask = RecognitionTask.SEGMENTATION
        mark_backend: str = SegmentationUsage.of_backend(backend).mark_backend_of(SegmentationUsage.family_of(backend))
        if not self._has_preset(task, mark_backend, preset_name):
            return None
        return self.base_model(task, mark_backend, preset_name)

    @classmethod
    def read_preset(cls, preset: ModelPreset) -> RecognitionModel:
        """
        Model of a preset as written in its file, read by the model class of its task and segmentation mode.

        Parameters
        ----------
        preset : ModelPreset
            Preset to read.

        Returns
        -------
        RecognitionModel
            Model of the preset.

        Raises
        ------
        KeyError
            If the preset lacks its section.
        ValueError
            If the section does not describe valid settings of the preset's backend.
        """
        match preset.task:
            case RecognitionTask.CLASSIFICATION:
                return ClassificationModel.from_preset(preset)
            case RecognitionTask.DETECTION:
                return DetectionModel.from_preset(preset)
            case RecognitionTask.SEGMENTATION:
                return cls._segmentation_model_of(preset)

    @staticmethod
    def _segmentation_model_of(preset: ModelPreset) -> RecognitionModel:
        match SegmentationMode.of_backend(preset.backend):
            case SegmentationMode.CONCEPT:
                return SegmentationModel.from_preset(preset)
            case SegmentationMode.PROMPTABLE:
                return PromptableSegmentationModel.from_preset(preset)
            case SegmentationMode.GENERATION:
                return MaskGenerationModel.from_preset(preset)
            case SegmentationMode.OBJECT_TRACKING:
                return ObjectTrackingModel.from_preset(preset)
            case SegmentationMode.CONCEPT_TRACKING:
                return ConceptTrackingModel.from_preset(preset)

    def box_detector_model(self, label: str) -> DetectionModel:
        """
        Build the detection preset finding the boxes a segmenter masks.

        Parameters
        ----------
        label : str
            ``"<backend>/<name>"`` of a detection preset.

        Returns
        -------
        DetectionModel
            Model of the preset as written in its file.

        Raises
        ------
        KeyError
            If the label is malformed or no such preset exists.
        TypeError
            If the preset is not a detection preset.
        """
        backend, separator, preset_name = label.partition("/")
        if not separator:
            raise KeyError(f"box detector must be written <backend>/<preset>. got {label!r}")
        model: RecognitionModel = self.base_model(RecognitionTask.DETECTION, backend, preset_name)
        if not isinstance(model, DetectionModel):
            raise TypeError(f"{label} is not a detection preset.")
        return model
