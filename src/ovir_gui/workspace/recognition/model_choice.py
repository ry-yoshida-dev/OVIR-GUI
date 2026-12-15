from collections.abc import Callable
from dataclasses import replace

from ...inference import (
    LicenseConsent,
    LicensedDependency,
    ModelSelection,
    ModelSelector,
    RecognitionModel,
    SegmentationTarget,
    SegmentationUsage,
    StoredWeights,
    WeightsStorage,
)
from ...prompting import QueryKind
from ...results import RecognitionTask
from ...storage import LicenseConsentStore
from ..jobs.background_planner import BackgroundPlanner
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from .settings import RecognitionSettings


class ModelChoice:
    """
    Model chosen for each task with its overrides, and the licenses of optional modules some models need.

    A task gets its preferred preset the first time it is chosen. A model needing a licensed module can be chosen only
    once the user accepted its license; accepted licenses are remembered in the data directory. Downloaded weights of
    the presets can be deleted from this computer, except those the chosen model loads. Changing how a segmentation
    model is used keeps its device, its precision and a batch size other than the preset's, and brings back the
    thresholds last set for that usage while the application runs. Whether objects are followed is remembered while a
    target that cannot be tracked is chosen.
    """

    def __init__(
        self,
        model_selector: ModelSelector,
        license_consent: LicenseConsent,
        license_store: LicenseConsentStore,
        weights_storage: WeightsStorage,
        settings: RecognitionSettings,
        planner: BackgroundPlanner,
        notifier: StatusNotifier,
        is_busy: Callable[[], bool],
        on_chosen: Callable[[], None],
    ) -> None:
        """
        Connect the choice to the settings and to what depends on the model.

        Parameters
        ----------
        model_selector : ModelSelector
            Presets of every task and the devices of this machine.
        license_consent : LicenseConsent
            Licenses accepted by the user.
        license_store : LicenseConsentStore
            File remembering the accepted licenses.
        weights_storage : WeightsStorage
            Downloaded weights of the presets on this computer.
        settings : RecognitionSettings
            Current task and the model chosen for each task.
        planner : BackgroundPlanner
            Background no longer pinned to another profile once a model is chosen.
        notifier : StatusNotifier
            Views told about accepted licenses and failed saves.
        is_busy : Callable[[], bool]
            Whether a foreground job or an export runs, which keeps the model fixed.
        on_chosen : Callable[[], None]
            Saves the session, tells the views and restarts the background after a model was chosen.
        """
        self._model_selector: ModelSelector = model_selector
        self._license_consent: LicenseConsent = license_consent
        self._license_store: LicenseConsentStore = license_store
        self._weights_storage: WeightsStorage = weights_storage
        self._settings: RecognitionSettings = settings
        self._planner: BackgroundPlanner = planner
        self._notifier: StatusNotifier = notifier
        self._is_busy: Callable[[], bool] = is_busy
        self._on_chosen: Callable[[], None] = on_chosen
        self._left_selections: dict[tuple[str, str], ModelSelection] = {}
        self._is_tracking_wanted: bool = False

    @property
    def model_selector(self) -> ModelSelector:
        """
        Presets of every task.

        Returns
        -------
        ModelSelector
            Selector given at construction.
        """
        return self._model_selector

    @property
    def license_consent(self) -> LicenseConsent:
        """
        Licensed modules the user accepted, in this run or an earlier one.

        Returns
        -------
        LicenseConsent
            Consent of the workspace.
        """
        return self._license_consent

    @property
    def selection(self) -> ModelSelection:
        """
        Model chosen for the current task.

        Returns
        -------
        ModelSelection
            Preset and overrides; the preferred preset of a task not chosen before.
        """
        task: RecognitionTask = self._settings.task
        if task not in self._settings.selections:
            self._settings.selections[task] = self._model_selector.default_selection(task)
        return self._settings.selections[task]

    def current_model(self) -> RecognitionModel:
        """
        Model chosen for the current task with its overrides.

        Returns
        -------
        RecognitionModel
            Model to recognize with.
        """
        return self._model_selector.model_of(self.selection)

    def is_image_prompt_supported(self) -> bool:
        """
        Whether the chosen model takes reference images.

        Returns
        -------
        bool
            True when it accepts visual queries.
        """
        return QueryKind.VISUAL in self.current_model().supported_query_kinds

    def select_model(self, selection: ModelSelection) -> None:
        """
        Choose the model and options of the current task used by the next recognitions.

        Parameters
        ----------
        selection : ModelSelection
            Preset of the current task and overrides.

        Raises
        ------
        KeyError
            If the preset does not exist.
        ValueError
            If a foreground job runs, the preset belongs to another task, or the device or an option is not available.
        ModuleNotFoundError
            If the model needs a licensed module that is not installed.
        PermissionError
            If the model needs a licensed module whose license has not been accepted.
        """
        if self._is_busy():
            raise ValueError("The model cannot be changed while an inference is running.")
        task: RecognitionTask = self._settings.task
        if selection.task is not task:
            raise ValueError(f"A {selection.task.value} model cannot be chosen while the task is {task.value}.")
        validated: ModelSelection = self._model_selector.validated(selection)
        self._license_consent.ensure_permitted(self._model_selector.model_of(validated))
        self._settings.selections[validated.task] = validated
        self._remember_tracking()
        self._planner.unpin()
        self._on_chosen()

    @property
    def usage(self) -> SegmentationUsage | None:
        """
        How the chosen segmentation model is used.

        Returns
        -------
        SegmentationUsage | None
            ``None`` for classification and detection.
        """
        selection: ModelSelection = self.selection
        if selection.task is not RecognitionTask.SEGMENTATION:
            return None
        return SegmentationUsage.of_backend(selection.backend)

    @property
    def is_tracking_available(self) -> bool:
        """
        Whether the chosen model can follow the objects of its target through videos.

        Returns
        -------
        bool
            False for classification and detection.
        """
        usage: SegmentationUsage | None = self.usage
        if usage is None:
            return False
        selection: ModelSelection = self.selection
        family: str = self._model_selector.family_of(selection.task, selection.backend)
        return SegmentationUsage(usage.target, is_tracking=True) in self._model_selector.usages_of(
            family, selection.preset_name
        )

    def select_usage(self, target: SegmentationTarget, is_tracking: bool | None) -> None:
        """
        Choose what the chosen segmentation model segments and whether it follows objects through videos.

        Parameters
        ----------
        target : SegmentationTarget
            What is segmented.
        is_tracking : bool | None
            Whether objects are followed, ignored when the model cannot track the target; ``None`` keeps what was last
            chosen for a target that can be tracked.

        Raises
        ------
        ValueError
            If the task is not segmentation, the model cannot segment the target or a foreground job runs.
        """
        current: ModelSelection = self.selection
        if current.task is not RecognitionTask.SEGMENTATION:
            raise ValueError(f"A {current.task.value} model has no segmentation target.")
        self._remember_tracking()
        family: str = self._model_selector.family_of(current.task, current.backend)
        backend: str = self._model_selector.closest_backend(
            current.task,
            family,
            current.preset_name,
            SegmentationUsage(target, self._is_tracking_wanted if is_tracking is None else is_tracking),
        )
        if SegmentationUsage.of_backend(backend).target is not target:
            raise ValueError(f"{family}/{current.preset_name} cannot segment: {target.title}.")
        if backend == current.backend:
            return
        chosen: ModelSelection = self._left_selections.get(
            (backend, current.preset_name)
        ) or self._model_selector.selection_of(current.task, backend, current.preset_name)
        self.select_model(
            replace(
                chosen,
                device=current.device,
                precision=current.precision,
                batch_size=self._batch_size_moving(current, chosen),
            )
        )
        self._left_selections[current.backend, current.preset_name] = current

    def _remember_tracking(self) -> None:
        usage: SegmentationUsage | None = self.usage
        if usage is not None and self.is_tracking_available:
            self._is_tracking_wanted = usage.is_tracking

    def _batch_size_moving(self, current: ModelSelection, chosen: ModelSelection) -> int | None:
        if current.batch_size is None:
            return chosen.batch_size
        if current.batch_size != self._preset_batch_size_of(current):
            return current.batch_size
        return self._preset_batch_size_of(chosen)

    def _preset_batch_size_of(self, selection: ModelSelection) -> int | None:
        return self._model_selector.selection_of(selection.task, selection.backend, selection.preset_name).batch_size

    def select_preset(self, family: str, preset_name: str) -> None:
        """
        Choose a preset of the current task with its own values.

        The aggregation is kept, as its steps on similarities score the stored classifications of every model, and so is
        the usage of a segmentation model when the new one offers it.

        Parameters
        ----------
        family : str
            Model family.
        preset_name : str
            Preset name.

        Raises
        ------
        KeyError
            If the preset does not exist.
        ValueError
            If a foreground job runs.
        ModuleNotFoundError
            If the model needs a licensed module that is not installed.
        PermissionError
            If the model needs a licensed module whose license has not been accepted.
        """
        task: RecognitionTask = self._settings.task
        if family not in self._model_selector.families_of(task):
            raise KeyError(f"No {task.value} model family is named {family}.")
        backend: str = self._model_selector.closest_backend(task, family, preset_name, self.usage)
        self.select_model(
            replace(
                self._model_selector.selection_of(task, backend, preset_name),
                aggregation=self.selection.aggregation,
            )
        )

    def accept_license(self, dependency: LicensedDependency) -> None:
        """
        Record that the user confirmed compliant use of a licensed module, allowing the models needing it.

        Parameters
        ----------
        dependency : LicensedDependency
            Accepted module.

        Raises
        ------
        ModuleNotFoundError
            If the module is not installed.
        """
        self._license_consent.accept(dependency)
        self._notifier.save_reporting_failure(
            lambda: self._license_store.save(self._license_consent.accepted), "Could not remember the accepted license"
        )
        self._notifier.changed(WorkspaceTopic.STATE)

    def stored_weights(self) -> tuple[StoredWeights, ...]:
        """
        List the downloaded weights of the presets of the current task.

        Returns
        -------
        tuple[StoredWeights, ...]
            One entry per checkpoint on this computer, in catalog order.
        """
        return self._weights_storage.stored(self._preset_weights_paths())

    def is_weights_in_use(self, weights_path: str) -> bool:
        """
        Whether the chosen model loads a checkpoint, as its own weights or those of its box detector.

        Parameters
        ----------
        weights_path : str
            Weights path of the checkpoint.

        Returns
        -------
        bool
            True when deleting the weights would remove what the chosen model runs with.
        """
        return weights_path in self.current_model().loading_signature()

    def delete_weights(self, weights_path: str) -> None:
        """
        Delete the downloaded weights of a preset of the current task.

        Its results are kept, and the weights are downloaded again when a model needing them loads.

        Parameters
        ----------
        weights_path : str
            Weights path of the preset.

        Raises
        ------
        KeyError
            If no preset of the current task uses the weights.
        ValueError
            If a foreground job runs or the chosen model loads the weights.
        FileNotFoundError
            If the weights are not on this computer.
        """
        if weights_path not in self._preset_weights_paths():
            raise KeyError(f"No model of this task uses {weights_path}.")
        if self._is_busy():
            raise ValueError("Weights cannot be deleted while an inference is running.")
        if self.is_weights_in_use(weights_path):
            raise ValueError(f"{weights_path} is used by the chosen model; choose another model to delete it.")
        self._weights_storage.delete(weights_path)

    def _preset_weights_paths(self) -> tuple[str, ...]:
        task: RecognitionTask = self._settings.task
        return tuple(
            self._model_selector.base_model(task, backend, preset_name).weights_path
            for family in self._model_selector.families_of(task)
            for preset_name in self._model_selector.preset_names_of(task, family)
            for backend in self._model_selector.backends_running(task, family, preset_name)
        )
