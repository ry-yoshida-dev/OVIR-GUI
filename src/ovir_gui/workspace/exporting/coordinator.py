from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from ...export import (
    ExportCancelled,
    ExportFailed,
    ExportItem,
    ExportProgress,
    ExportReport,
    ExportSelection,
    ExportStep,
    ResultExporter,
)
from ...inference import ModelProfile
from ...media import FrameKey, MediaKind
from ...result_library import ResultCatalog, ResultLibrary, StoredResult
from ...wording import CountedNoun
from ..classes.workbench import ClassWorkbench
from ..messages.action_reply import ActionReply
from ..messages.status_notifier import StatusNotifier
from ..messages.topic import WorkspaceTopic
from ..result_read_model import ResultReadModel
from ..review.settings import ReviewSettings
from ..scheduling.task_scheduler import TaskScheduler
from ..working_state import WorkingState
from .activity import ExportActivity
from .plan import ExportPlan
from .preview_source import ExportPreviewSource
from .request import ExportRequest


class ExportCoordinator:
    """
    Plans exports of the stored results of the images or the videos and writes them off the owning thread.

    Only pictures with a stored result are written; pictures still to be inferred are counted in the plan and left out.
    While the files are written the workspace counts as busy and the views follow the stage and count reached; a
    cancelled export stops at the next picture and removes the files it created. The last finished export is kept for
    downloading.
    """

    def __init__(
        self,
        scheduler: TaskScheduler,
        notifier: StatusNotifier,
        working: WorkingState,
        library: ResultLibrary,
        read_model: ResultReadModel,
        review: ReviewSettings,
        workbench: ClassWorkbench,
        current_profile: Callable[[], ModelProfile],
        is_busy: Callable[[], bool],
        resume_background: Callable[[], None],
    ) -> None:
        """
        Connect the coordinator to the results it exports.

        Parameters
        ----------
        scheduler : TaskScheduler
            Thread owning the workspace, running the writing elsewhere.
        notifier : StatusNotifier
            Views told about the export.
        working : WorkingState
            Open media and shown profile.
        library : ResultLibrary
            Stored results.
        read_model : ResultReadModel
            Recognized and pending pictures.
        review : ReviewSettings
            Review filter of each task.
        workbench : ClassWorkbench
            Classes naming and coloring the findings.
        current_profile : Callable[[], ModelProfile]
            Profile of the chosen model, the only one able to recognize pending pictures.
        is_busy : Callable[[], bool]
            Whether a foreground job or an export runs.
        resume_background : Callable[[], None]
            Resumes background recognition once an export ended.
        """
        self._scheduler: TaskScheduler = scheduler
        self._notifier: StatusNotifier = notifier
        self._working: WorkingState = working
        self._library: ResultLibrary = library
        self._read_model: ResultReadModel = read_model
        self._review: ReviewSettings = review
        self._workbench: ClassWorkbench = workbench
        self._current_profile: Callable[[], ModelProfile] = current_profile
        self._is_busy: Callable[[], bool] = is_busy
        self._resume_background: Callable[[], None] = resume_background
        self._progress: ExportProgress | None = None
        self._activity: ExportActivity | None = None
        self._last_export: ExportReport | None = None
        self._last_export_media_kind: MediaKind | None = None

    @property
    def is_exporting(self) -> bool:
        """
        Whether files are being written.

        Returns
        -------
        bool
            True from the start of writing until it ends.
        """
        return self._activity is not None

    @property
    def activity(self) -> ExportActivity | None:
        """
        Export being written, apart from what the inference worker is doing meanwhile.

        Returns
        -------
        ExportActivity | None
            Media kind, stage and count reached; ``None`` while nothing is written.
        """
        return self._activity

    @property
    def last_export(self) -> ExportReport | None:
        """
        Latest finished export.

        Returns
        -------
        ExportReport | None
            ``None`` before the first export.
        """
        return self._last_export

    @property
    def last_export_media_kind(self) -> MediaKind | None:
        """
        Kind of the media the last finished export wrote.

        Returns
        -------
        MediaKind | None
            ``None`` before the first export.
        """
        return self._last_export_media_kind

    @staticmethod
    def default_directory(working_directory: Path) -> Path:
        """
        Directory an export writes to unless the user chooses another.

        Parameters
        ----------
        working_directory : Path
            Directory the application was started in.

        Returns
        -------
        Path
            ``exports/<timestamp>`` under the working directory.
        """
        return working_directory / "exports" / datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")

    def plan(self, media_kind: MediaKind) -> ExportPlan:
        """
        Plan what an export of the images or the videos would write now.

        The export covers the shown profile, or the chosen model when none is shown.

        Parameters
        ----------
        media_kind : MediaKind
            Whether the images or the videos are exported.

        Returns
        -------
        ExportPlan
            Profile, counts of the media kind and why the export cannot start, if it cannot.
        """
        current_profile: ModelProfile = self._current_profile()
        profile: ModelProfile = self._working.shown_profile or current_profile
        pending: tuple[FrameKey, ...] = tuple(
            key
            for key in self._read_model.pending_keys(profile, self._working.media.values())
            if key.media_kind is media_kind
        )
        catalog: ResultCatalog | None = self._library.catalog_of(profile) if profile in self._library else None
        picture_count: int = (
            0 if catalog is None else sum(1 for key in self._exportable_keys(catalog) if key.media_kind is media_kind)
        )
        issue: str = ""
        if self._is_busy():
            issue = "An inference or export is running."
        elif picture_count == 0:
            is_file_changed: bool = catalog is not None and any(
                key.media_kind is media_kind for key in self._read_model.recognized_keys(catalog)
            )
            issue = (
                "The files changed after they were inferred; infer them again."
                if is_file_changed
                else "Nothing is inferred yet."
            )
        return ExportPlan(
            profile=profile,
            media_kind=media_kind,
            picture_count=picture_count,
            pending_count=len(pending),
            is_pending_inferable=profile == current_profile,
            issue=issue,
        )

    def preview_source(
        self, media_kind: MediaKind, listed_indices: Mapping[FrameKey, frozenset[int]] | None
    ) -> ExportPreviewSource:
        """
        Collect what a label preview of the stored results of the planned profile is written from now.

        Parameters
        ----------
        media_kind : MediaKind
            Whether the images or the videos are exported.
        listed_indices : Mapping[FrameKey, frozenset[int]] | None
            Pictures the image table lists with their listed findings; ``None`` for videos.

        Returns
        -------
        ExportPreviewSource
            Exported pictures, task, classes, shown picture and open media.
        """
        profile: ModelProfile = self.plan(media_kind).profile
        return ExportPreviewSource(
            select_items=(
                self._selection(profile, media_kind, listed_indices) if profile in self._library else list[ExportItem]
            ),
            task=profile.task,
            class_names=self._workbench.class_names,
            shown_key=self._working.current_key,
            media=self._working.media,
        )

    def start(self, request: ExportRequest) -> ActionReply:
        """
        Write the stored results of the images or the videos of the shown profile.

        Parameters
        ----------
        request : ExportRequest
            Options chosen by the user.

        Returns
        -------
        ActionReply
            Started or refused.
        """
        plan: ExportPlan = self.plan(request.media_kind)
        if plan.issue:
            return ActionReply.rejected(plan.issue)
        self.write(plan.profile, request, lambda failure: self._resume_background())
        return ActionReply.done()

    def cancel(self) -> None:
        """Stop the running export at the next picture; it removes the files it created. Nothing runs: no-op."""
        if self._progress is None or self._activity is None or self._activity.is_cancelling:
            return
        self._progress.cancel()
        self._activity = replace(self._activity, is_cancelling=True)
        self._notifier.changed(WorkspaceTopic.STATE)

    def write(self, profile: ModelProfile, request: ExportRequest, on_ended: Callable[[str | None], None]) -> None:
        """
        Write the stored results of a profile off the owning thread.

        Parameters
        ----------
        profile : ModelProfile
            Profile whose results are written.
        request : ExportRequest
            Options chosen by the user.
        on_ended : Callable[[str | None], None]
            Called on the owning thread once the export ended and was reported, with why nothing was exported, or
            ``None`` after a finished export.
        """
        if profile not in self._library:
            self._notifier.inform("Nothing to export.")
            on_ended("Nothing to export.")
            return
        select_items: Callable[[], list[ExportItem]] = self._selection(
            profile, request.media_kind, request.listed_indices
        )
        catalog: ResultCatalog = self._library.catalog_of(profile)
        changed_count: int = sum(
            1
            for key in set(self._read_model.recognized_keys(catalog)).difference(self._exportable_keys(catalog))
            if key.media_kind is request.media_kind
            and (request.listed_indices is None or key in request.listed_indices)
        )
        exporter: ResultExporter = ResultExporter(
            self._working.media, self._workbench.class_colors(), request.is_label_confidence_shown
        )
        class_names: tuple[str, ...] = self._workbench.class_names
        progress: ExportProgress = ExportProgress(
            lambda step: self._scheduler.dispatch(lambda: self._on_step(progress, step))
        )
        self._progress = progress
        self._activity = ExportActivity(
            media_kind=request.media_kind, step=ExportStep("Preparing", None, None), is_cancelling=False
        )
        self._notifier.changed(WorkspaceTopic.STATE)
        self._scheduler.run_blocking(
            lambda: exporter.write(select_items(), profile.task, request.options, class_names, progress),
            lambda report: self._on_written(report, request.media_kind, changed_count, on_ended),
            lambda error: self._on_failed(error, on_ended),
        )

    def _selection(
        self,
        profile: ModelProfile,
        media_kind: MediaKind,
        listed_indices: Mapping[FrameKey, frozenset[int]] | None,
    ) -> Callable[[], list[ExportItem]]:
        # Reviewing the findings of thousands of pictures takes long, so it is left to the exporting thread.
        catalog: ResultCatalog = self._library.catalog_of(profile)
        selection: ExportSelection = ExportSelection(
            review_filter=self._review.filter_of(profile.task), listed_indices=listed_indices
        )
        pictures: list[tuple[FrameKey, StoredResult, float | None]] = []
        for frame_key in self._exportable_keys(catalog):
            is_unlisted: bool = listed_indices is not None and frame_key not in listed_indices
            if frame_key.media_kind is not media_kind or is_unlisted:
                continue
            stored: StoredResult | None = catalog.stored_of(frame_key)
            if stored is not None:
                seconds: float | None = self._working.media[frame_key.path].seconds_at(frame_key)
                pictures.append((frame_key, stored, seconds))
        return lambda: [selection.item_of(*picture) for picture in pictures]

    def _exportable_keys(self, catalog: ResultCatalog) -> tuple[FrameKey, ...]:
        # The findings of a replaced file are those of another picture.
        return tuple(
            key
            for key in self._read_model.recognized_keys(catalog)
            if (stored := catalog.stored_of(key)) is not None and not self._read_model.is_file_changed(key, stored)
        )

    def _on_step(self, progress: ExportProgress, step: ExportStep) -> None:
        if progress is not self._progress or self._activity is None:
            return
        self._activity = replace(self._activity, step=step)
        self._notifier.changed(WorkspaceTopic.STATE)

    def _ended(self) -> None:
        self._progress = None
        self._activity = None

    def _on_written(
        self, report: ExportReport, media_kind: MediaKind, changed_count: int, on_ended: Callable[[str | None], None]
    ) -> None:
        self._ended()
        self._last_export = report
        self._last_export_media_kind = media_kind
        annotated_note: str = "" if report.annotated_count is None else f", {report.annotated_count} annotated"
        skipped: list[str] = []
        if report.skipped_count:
            skipped.append(f"{report.skipped_count} unreadable skipped")
        if changed_count:
            skipped.append(f"{changed_count} left out as their files changed after they were inferred")
        if report.outdated_kept_count:
            copies: str = CountedNoun("outdated copy", "outdated copies").format_count(report.outdated_kept_count)
            skipped.append(f"kept {copies} in the folders of other classes, changed since they were exported")
        removed_note: str = (
            f", removed {CountedNoun('outdated copy', 'outdated copies').format_count(report.outdated_removed_count)}"
            if report.outdated_removed_count
            else ""
        )
        skipped_note: str = f" ({'; '.join(skipped)})" if skipped else ""
        pictures: str = CountedNoun("picture").format_count(report.picture_count)
        findings: str = CountedNoun("finding").format_count(report.finding_count)
        files: str = CountedNoun("file").format_count(report.file_count)
        self._notifier.inform(
            f"Exported {report.format_name}: {pictures}{skipped_note}, {findings}, {files}"
            + f"{annotated_note}{removed_note} "
            + f"to {report.output_directory}.",
            is_warning=bool(skipped),
        )
        on_ended(None)

    def _on_failed(self, error: Exception, on_ended: Callable[[str | None], None]) -> None:
        self._ended()
        failure: str
        if isinstance(error, ExportCancelled):
            failure = self._cancelled_message(error)
            self._notifier.inform(failure)
        else:
            failure = self._failed_message(error)
            self._notifier.alert("Export failed", failure)
        on_ended(failure)

    @staticmethod
    def _failed_message(error: Exception) -> str:
        if not isinstance(error, ExportFailed) or error.replaced_count == 0:
            return str(error)
        files: str = CountedNoun("file").format_count(error.replaced_count)
        return f"{error}\n{files} of an earlier export had already been replaced and cannot be restored."

    @staticmethod
    def _cancelled_message(cancelled: ExportCancelled) -> str:
        files: CountedNoun = CountedNoun("file")
        removed: str = (
            "nothing had been written"
            if cancelled.removed_count == 0
            else f"removed the {files.format_count(cancelled.removed_count)} it had written"
        )
        replaced: str = (
            ""
            if cancelled.replaced_count == 0
            else f"; {files.format_count(cancelled.replaced_count)} it had already replaced cannot be restored"
        )
        return f"Export cancelled; {removed}{replaced}."
