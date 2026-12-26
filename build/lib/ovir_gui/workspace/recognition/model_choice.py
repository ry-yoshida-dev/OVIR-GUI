from collections.abc import Callable
from dataclasses import replace
from functools import partial

from ...inference import (
    LicenseConsent,
    LicensedDependency,
    ModelSelection,
    ModelSelector,
    ModelSetup,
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
        self._left_setups: dict[tuple[str, str], ModelSetup] = {}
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
    def setup(self) -> ModelSetup:
        """
        Model chosen for the current task.

        Returns
        -------
        ModelSetup
            Preset and overrides; the preferred preset of a task not chosen before.
        """
        task: RecognitionTask = self._settings.task
        if task not in self._settings.setups:
            self._settings.setups[task] = self._model_selector.default_setup(task)
        return self._settings.setups[task]

    def current_model(self) -> RecognitionModel:
        """
        Model chosen for the current task with its overrides.

        Returns
        -------
        RecognitionModel
            Model to recognize with.
        """
        return self._model_selector.model_of(self.setup)

    def is_image_prompt_supported(self) -> bool:
        """
        Whether the chosen model takes reference images.

        Returns
        -------
        bool
            True when it accepts visual queries.
        """
        return QueryKind.VISUAL in self.current_model().supported_query_kinds

    def select_settings(self, selection: ModelSelection) -> None:
        """
        Choose the model and options of the current task as the model settings send them.

        Parameters
        ----------
        selection : ModelSelection
            Flat selection of a preset of the current task with the values of every kind of model; those the model
            does not read are dropped.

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
        self._ensure_choosable(selection.task)
        self.select_model(self._model_selector.setup_of(selection))

    def select_model(self, setup: ModelSetup) -> None:
        """
        Choose the model and options of the current task used by the next recognitions.

        Parameters
        ----------
        setup : ModelSetup
            Preset of the current task and overrides.

        Raises
        ------
        KeyError
            If the preset does not exist.
        ValueError
            If a foreground job runs, the preset belongs to another task, or the device is not available.
        ModuleNotFoundError
            If the model needs a licensed module that is not installed.
        PermissionError
            If the model needs a licensed module whose license has not been accepted.
        """
        self._ensure_choosable(setup.task)
        validated: ModelSetup = self._model_selector.validated(setup)
        self._license_consent.ensure_permitted(self._model_selector.model_of(validated))
        self._settings.setups[validated.task] = validated
        self._remember_tracking()
        self._planner.unpin()
        self._on_chosen()

    def _ensure_choosable(self, task: RecognitionTask) -> None:
        if self._is_busy():
            raise ValueError("The model cannot be changed while an inference is running.")
        if task is not self._settings.task:
            raise ValueError(f"A {task.value} model cannot be chosen while the task is {self._settings.task.value}.")

    @property
    def usage(self) -> SegmentationUsage | None:
        """
        How the chosen segmentation model is used.

        Returns
        -------
        SegmentationUsage | None
            ``None`` for classification and detection.
        """
        setup: ModelSetup = self.setup
        if setup.task is not RecognitionTask.SEGMENTATION:
            return None
        return SegmentationUsage.of_backend(setup.backend)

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
        setup: ModelSetup = self.setup
        family: str = self._model_selector.family_of(setup.task, setup.backend)
        return SegmentationUsage(usage.target, is_tracking=True) in self._model_selector.usages_of(
            family, setup.preset_name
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
        current: ModelSetup = self.setup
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
        chosen: ModelSetup = self._left_setups.get((backend, current.preset_name)) or self._model_selector.preset_setup(
            current.task, backend, current.preset_name
        )
        self.select_model(
            replace(
                chosen,
                device=current.device,
                precision=current.precision,
                overrides=chosen.overrides.with_batch_size(self._batch_size_moving(current, chosen)),
                picture_long_side_limit=current.picture_long_side_limit,
            )
        )
        self._left_setups[current.backend, current.preset_name] = current

    def _remember_tracking(self) -> None:
        usage: SegmentationUsage | None = self.usage
        if usage is not None and self.is_tracking_available:
            self._is_tracking_wanted = usage.is_tracking

    def _batch_size_moving(self, current: ModelSetup, chosen: ModelSetup) -> int | None:
        if current.overrides.batch_size is None:
            return chosen.overrides.batch_size
        if current.overrides.batch_size != self._preset_batch_size_of(current):
            return current.overrides.batch_size
        return self._preset_batch_size_of(chosen)

    def _preset_batch_size_of(self, setup: ModelSetup) -> int | None:
        return self._model_selector.preset_setup(setup.task, setup.backend, setup.preset_name).overrides.batch_size

    def select_preset(self, family: str, preset_name: str) -> None:
        """
        Choose a preset of the current task with its own values.

        The aggregation is kept, as its steps on similarities score the stored classifications of every model, and so is
        the usage of a segmentation model when the new one offers it, and the size large pictures are shrunk to, which
        depends on the memory of the computer rather than on the model.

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
        chosen: ModelSetup = self._model_selector.preset_setup(task, backend, preset_name)
        self.select_model(
            replace(
                chosen,
                overrides=chosen.overrides.carried_over(self.setup.overrides),
                picture_long_side_limit=self.setup.picture_long_side_limit,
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

    def weights_deletion(self, weights_path: str) -> Callable[[], None]:
        """
        Check that the downloaded weights of a preset of the current task can be deleted, and return their deletion.

        Its results are kept, and the weights are downloaded again when a model needing them loads. The deletion reads
        and removes large folders, so it is meant to run off the owning thread.

        Parameters
        ----------
        weights_path : str
            Weights path of the preset.

        Returns
        -------
        Callable[[], None]
            Deletes the weights; raises ``FileNotFoundError`` if they are not on this computer.

        Raises
        ------
        KeyError
            If no preset of the current task uses the weights.
        ValueError
            If a foreground job runs or the chosen model loads the weights.
        """
        if weights_path not in self._preset_weights_paths():
            raise KeyError(f"No model of this task uses {weights_path}.")
        if self._is_busy():
            raise ValueError("Weights cannot be deleted while an inference is running.")
        if self.is_weights_in_use(weights_path):
            raise ValueError(f"{weights_path} is used by the chosen model; choose another model to delete it.")
        return partial(self._weights_storage.delete, weights_path)

    def _preset_weights_paths(self) -> tuple[str, ...]:
        task: RecognitionTask = self._settings.task
        return tuple(
            self._model_selector.base_model(task, backend, preset_name).weights_path
            for family in self._model_selector.families_of(task)
            for preset_name in self._model_selector.preset_names_of(task, family)
            for backend in self._model_selector.backends_running(task, family, preset_name)
        )
