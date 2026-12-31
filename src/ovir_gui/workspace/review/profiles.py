from collections.abc import Callable, Collection, Iterable, Mapping

from ...inference import ModelProfile, RecognitionModel
from ...media import FrameKey
from ...result_library import ResultCatalog, ResultLibrary, StoredResult
from ...storage import ResultsSnapshot
from ...wording import CountedNoun
from ..jobs.background_planner import BackgroundPlanner
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from ..recognition.settings import RecognitionSettings
from ..result_read_model import ResultReadModel
from ..saved_results import SavedResults
from ..scheduling.deferred_saver import DeferredSaver
from ..step_history import StepHistory
from ..working_state import WorkingState
from .acceptance_change import AcceptanceChange
from .picture_rejections import PictureRejections


class ResultProfiles:
    """
    Which stored profile is shown and compared, and the user's review of its findings.

    Showing a profile other than the chosen model's keeps the background away from it until the user runs that model
    again. Results are saved shortly after every change. Keeping and rejecting findings can be undone and redone while
    the same results are shown.
    """

    def __init__(
        self,
        working: WorkingState,
        settings: RecognitionSettings,
        library: ResultLibrary,
        read_model: ResultReadModel,
        planner: BackgroundPlanner,
        notifier: StatusNotifier,
        results_saver: DeferredSaver[ResultsSnapshot],
        saved_results: SavedResults,
        current_model: Callable[[], RecognitionModel],
        interrupt_background: Callable[[], None],
        resume_background: Callable[[], None],
        stop_jobs_of: Callable[[Collection[ModelProfile]], None],
    ) -> None:
        """
        Connect the profiles to the results and to what follows a switch.

        Parameters
        ----------
        working : WorkingState
            Shown and compared profiles.
        settings : RecognitionSettings
            Current task.
        library : ResultLibrary
            Stored results of every profile.
        read_model : ResultReadModel
            Profiles of the current task and the shown catalog.
        planner : BackgroundPlanner
            Background kept away from a shown profile other than the chosen model's.
        notifier : StatusNotifier
            Views told about changes.
        results_saver : DeferredSaver[ResultsSnapshot]
            Saver of the results after every change.
        saved_results : SavedResults
            Forgets the results of removed profiles, saved ones included.
        current_model : Callable[[], RecognitionModel]
            Model chosen for the current task.
        interrupt_background : Callable[[], None]
            Asks a running background job to yield.
        resume_background : Callable[[], None]
            Resumes the background and starts its next job.
        stop_jobs_of : Callable[[Collection[ModelProfile]], None]
            Stops the jobs recognizing with profiles whose results are removed.
        """
        self._working: WorkingState = working
        self._settings: RecognitionSettings = settings
        self._library: ResultLibrary = library
        self._read_model: ResultReadModel = read_model
        self._planner: BackgroundPlanner = planner
        self._notifier: StatusNotifier = notifier
        self._results_saver: DeferredSaver[ResultsSnapshot] = results_saver
        self._saved_results: SavedResults = saved_results
        self._current_model: Callable[[], RecognitionModel] = current_model
        self._interrupt_background: Callable[[], None] = interrupt_background
        self._resume_background: Callable[[], None] = resume_background
        self._stop_jobs_of: Callable[[Collection[ModelProfile]], None] = stop_jobs_of
        self._acceptance_history: StepHistory[AcceptanceChange] = StepHistory()

    def select(self, profile: ModelProfile) -> None:
        """
        Show the results of a stored profile; the background keeps away while it differs from the chosen model.

        Parameters
        ----------
        profile : ModelProfile
            Stored profile of the current task.

        Raises
        ------
        KeyError
            If the profile is not stored.
        ValueError
            If the profile belongs to another task.
        """
        self._library.catalog_of(profile)
        if profile.task is not self._settings.task:
            raise ValueError(f"These are {profile.task.value} results; choose that task to show them.")
        if profile == self._current_model().profile():
            self._planner.unpin()
        else:
            self._planner.pin()
            self._interrupt_background()
        self.display(profile)
        self._resume_background()

    def remove(self, profiles: tuple[ModelProfile, ...]) -> None:
        """
        Forget the results of several profiles at once, stopping the jobs that recognize with them.

        Parameters
        ----------
        profiles : tuple[ModelProfile, ...]
            Profiles to forget; those that are not stored are skipped.
        """
        if not profiles:
            return
        self._stop_jobs_of(profiles)
        self._saved_results.forget_profiles(profiles)
        if self._working.compared_profile in profiles:
            self._working.compared_profile = None
        if self._working.shown_profile in profiles:
            self.display(self._profile_of_task())
            self._planner.unpin()
            self._resume_background()
            return
        self._notifier.changed(WorkspaceTopic.STATE)

    def compare_with(self, profile: ModelProfile | None) -> None:
        """
        Compare the shown results with another stored profile of the task, or stop comparing.

        Parameters
        ----------
        profile : ModelProfile | None
            Stored profile other than the shown one; ``None`` stops comparing.
        """
        self.restore_comparison(profile)
        self._notifier.changed(WorkspaceTopic.STATE)

    def restore_comparison(self, profile: ModelProfile | None) -> None:
        """
        Compare with a profile kept from before without telling the views, unless it can no longer be compared.

        Parameters
        ----------
        profile : ModelProfile | None
            Profile compared with before; one forgotten, shown or of another task stops comparing.
        """
        is_comparable: bool = (
            profile is not None
            and profile in self._library
            and profile != self._working.shown_profile
            and profile.task is self._settings.task
        )
        self._working.compared_profile = profile if is_comparable else None

    def set_accepted(self, findings: Mapping[FrameKey, Iterable[int]], is_accepted: bool) -> None:
        """
        Keep or reject findings of the shown results.

        Parameters
        ----------
        findings : Mapping[FrameKey, Iterable[int]]
            Finding indices per picture.
        is_accepted : bool
            True to keep them, False to reject them.

        Raises
        ------
        KeyError
            If no results are shown or a picture has not been recognized.
        IndexError
            If an index is outside the findings of its picture.

        Every picture is checked before any is changed, so an error leaves every finding as it was.
        """
        catalog: ResultCatalog | None = self._read_model.shown_catalog()
        if catalog is None:
            raise KeyError("No results are shown.")
        for frame_key, indices in findings.items():
            stored: StoredResult | None = catalog.stored_of(frame_key)
            if stored is None:
                raise KeyError(f"{frame_key.label} has not been recognized")
            _ = stored.with_accepted(frozenset(indices), is_accepted)
        pictures: dict[FrameKey, PictureRejections] = {}
        finding_count: int = 0
        for frame_key, indices in findings.items():
            index_set: frozenset[int] = frozenset(indices)
            before: StoredResult | None = catalog.stored_of(frame_key)
            catalog.set_accepted(frame_key, index_set, is_accepted)
            after: StoredResult | None = catalog.stored_of(frame_key)
            finding_count += len(index_set)
            if before is not None and after is not None and before.rejected_indices != after.rejected_indices:
                pictures[frame_key] = PictureRejections(after, before.rejected_indices, after.rejected_indices)
        if pictures:
            verb: str = "keeping" if is_accepted else "rejecting"
            description: str = f"{verb} {CountedNoun('finding').format_count(finding_count)}"
            self._acceptance_history.record(catalog, AcceptanceChange(description, pictures))
        self._results_saver.schedule()
        self._notifier.changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)

    @property
    def acceptance_undo_description(self) -> str | None:
        """What undoing would take back, such as ``rejecting 67 findings``; ``None`` when there is nothing to undo."""
        return self._acceptance_history.undo_description(self._read_model.shown_catalog())

    @property
    def acceptance_redo_description(self) -> str | None:
        """What redoing would apply again; ``None`` when there is nothing to redo."""
        return self._acceptance_history.redo_description(self._read_model.shown_catalog())

    def undo_acceptance(self) -> None:
        """
        Take back the last keeping or rejecting of findings of the shown results.

        Every changed picture gets its earlier rejections back; in one recognized again since, those findings that
        were found again.

        Raises
        ------
        IndexError
            If there is nothing to undo.
        """
        catalog: ResultCatalog | None = self._read_model.shown_catalog()
        change: AcceptanceChange = self._acceptance_history.take_undo(catalog)
        self._apply_acceptance(catalog, change.reversed())
        self._notifier.inform(f"Undid {change.description}.")

    def redo_acceptance(self) -> None:
        """
        Apply the last undone keeping or rejecting of findings of the shown results again.

        Raises
        ------
        IndexError
            If there is nothing to redo.
        """
        catalog: ResultCatalog | None = self._read_model.shown_catalog()
        change: AcceptanceChange = self._acceptance_history.take_redo(catalog)
        self._apply_acceptance(catalog, change)
        self._notifier.inform(f"Redid {change.description}.")

    def _apply_acceptance(self, catalog: ResultCatalog | None, change: AcceptanceChange) -> None:
        if catalog is None:
            return
        for frame_key, rejections in change.pictures.items():
            stored: StoredResult | None = catalog.stored_of(frame_key)
            if stored is not None and stored.media_stamp == rejections.reviewed.media_stamp:
                catalog.restore(frame_key, rejections.applied_to(stored, catalog.renames))
                catalog.withhold_rejections_of(frame_key, rejections.reviewed_after)
        self._results_saver.schedule()
        self._notifier.changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)

    def show_profile_of_task(self) -> None:
        """Show the chosen model's results of the current task, else its latest stored profile, else nothing."""
        self._working.shown_profile = self._profile_of_task()

    def _profile_of_task(self) -> ModelProfile | None:
        profiles: tuple[ModelProfile, ...] = self._read_model.task_profiles()
        if not profiles:
            return None
        current: ModelProfile = self._current_model().profile()
        return current if current in profiles else profiles[-1]

    def switch_to(self, profile: ModelProfile) -> None:
        """
        Store a profile about to receive results and show it.

        Parameters
        ----------
        profile : ModelProfile
            Profile of a starting job.
        """
        self._library.add(profile)
        if profile == self._working.shown_profile:
            self._working.shown_profile = profile
        else:
            self.display(profile)

    def display(self, profile: ModelProfile | None) -> None:
        """
        Show the results of a profile, or none, and stop comparing it with itself.

        Parameters
        ----------
        profile : ModelProfile | None
            Profile to show; ``None`` shows no results.
        """
        self._working.shown_profile = profile
        if self._working.compared_profile == profile:
            self._working.compared_profile = None
        self._notifier.changed(WorkspaceTopic.STATE, WorkspaceTopic.RESULTS)
