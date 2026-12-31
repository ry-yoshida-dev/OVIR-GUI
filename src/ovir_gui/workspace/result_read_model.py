from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path

from ..analysis import AnalysisSnapshot
from ..inference import ModelProfile
from ..media import FrameKey, MediaItem, MediaStamp, VideoSampling
from ..prompting import FramePrompt, PicturePrompts, PromptChange, PromptSignature, QueryKind
from ..result_library import ProfileSummary, ResultCatalog, ResultLibrary, StoredResult
from ..review import ClassThresholds, DuplicateSuppression, ReviewFilter
from .classes.workbench import ClassWorkbench
from .counting.change_basis import ChangeBasis
from .counting.coverage import FileCoverage
from .counting.file_cache import FileCache
from .counting.finding_counter import FindingCounter
from .jobs.background_planner import BackgroundPlanner
from .recognition.media_state import MediaState
from .recognition.media_status import MediaStatus
from .recognition.result_change import ResultChange
from .recognition.settings import RecognitionSettings
from .review.settings import ReviewSettings
from .working_state import WorkingState

type CoverageContext = tuple[
    ResultCatalog, VideoSampling, PromptSignature, frozenset[QueryKind], bool, frozenset[FrameKey]
]
type CoverageVersion = tuple[MediaItem, int, FramePrompt, MediaStamp | None]


class ResultReadModel:
    """
    Answers what the stored results say about the open media.

    It tells which pictures are recognized, which are up to date with the current classes and drawings, and the
    statistics and comparisons of the shown results.

    A result is up to date while what the classes and drawings query on its picture, narrowed to the query kinds of
    its profile, is what it was recognized with, and while its media file is the one that was recognized. The
    counts of every file are kept until something they depend on changes, so asking again while results arrive counts
    only the changed files.
    """

    def __init__(
        self,
        working: WorkingState,
        settings: RecognitionSettings,
        library: ResultLibrary,
        workbench: ClassWorkbench,
        review: ReviewSettings,
        planner: BackgroundPlanner,
    ) -> None:
        """
        Connect the read model to the state it reads; nothing is counted yet.

        Parameters
        ----------
        working : WorkingState
            Open media and shown profiles.
        settings : RecognitionSettings
            Current task and sampling.
        library : ResultLibrary
            Stored results of every profile.
        workbench : ClassWorkbench
            Classes and drawings the results depend on.
        review : ReviewSettings
            Review filter of the current task.
        planner : BackgroundPlanner
            Pictures that could not be recognized.
        """
        self._working: WorkingState = working
        self._settings: RecognitionSettings = settings
        self._library: ResultLibrary = library
        self._workbench: ClassWorkbench = workbench
        self._review: ReviewSettings = review
        self._planner: BackgroundPlanner = planner
        self._expected_keys: FileCache[VideoSampling, MediaItem, tuple[FrameKey, ...]] = FileCache()
        self._coverages: defaultdict[ModelProfile, FileCache[CoverageContext, CoverageVersion, FileCoverage]] = (
            defaultdict(FileCache)
        )
        self._kept_counters: defaultdict[ModelProfile, FindingCounter] = defaultdict(
            lambda: FindingCounter(lambda review_filter, stored: len(stored.kept_indices(review_filter)))
        )
        self._listed_counters: defaultdict[ModelProfile, FindingCounter] = defaultdict(
            lambda: FindingCounter(lambda review_filter, stored: review_filter.finding_count_of(stored.result))
        )

    def shown_catalog(self) -> ResultCatalog | None:
        """
        Results of the shown profile.

        Returns
        -------
        ResultCatalog | None
            ``None`` while no profile is shown.
        """
        return self.catalog_of(self._working.shown_profile)

    def compared_catalog(self) -> ResultCatalog | None:
        """
        Results of the compared profile.

        Returns
        -------
        ResultCatalog | None
            ``None`` while none is compared.
        """
        return self.catalog_of(self._working.compared_profile)

    def task_profiles(self) -> tuple[ModelProfile, ...]:
        """
        List the stored profiles of the current task.

        Returns
        -------
        tuple[ModelProfile, ...]
            Profiles in the order they were added.
        """
        return tuple(profile for profile in self._library.profiles if profile.task is self._settings.task)

    def signature_for(self, profile: ModelProfile) -> Callable[[FrameKey], PromptSignature]:
        """
        Return what the current classes and drawings query on each picture, as results of a profile depend on them.

        Parameters
        ----------
        profile : ModelProfile
            Profile whose results are checked; a sequential profile depends on the drawings of whole videos.

        Returns
        -------
        Callable[[FrameKey], PromptSignature]
            Signature of a picture with every query kind, before narrowing to the profile.
        """
        class_signature: PromptSignature = self._workbench.class_signature
        prompts: PicturePrompts = self._workbench.picture_board.prompts

        signatures: dict[FramePrompt, PromptSignature] = {}

        def current_of(frame_key: FrameKey) -> PromptSignature:
            drawings: FramePrompt = prompts.relevant_to(frame_key, profile.is_sequential)
            signature: PromptSignature | None = signatures.get(drawings)
            if signature is None:
                signature = class_signature.with_drawings(drawings)
                signatures[drawings] = signature
            return signature

        return current_of

    def expected_keys(self, item: MediaItem) -> tuple[FrameKey, ...]:
        """
        Pictures of a file that are recognized.

        Parameters
        ----------
        item : MediaItem
            Open image or video.

        Returns
        -------
        tuple[FrameKey, ...]
            The image, or the sampled frames of the video.
        """
        sampling: VideoSampling = self._settings.sampling
        self._expected_keys.use(sampling)
        return self._expected_keys.value_of(item.path, item, lambda: item.frame_keys(sampling))

    def recognized_keys(self, catalog: ResultCatalog) -> tuple[FrameKey, ...]:
        """
        Pictures of the open media a catalog holds, in media and frame order.

        Parameters
        ----------
        catalog : ResultCatalog
            Results of a profile.

        Returns
        -------
        tuple[FrameKey, ...]
            Recognized pictures of the open media.
        """
        return tuple(key for path in self._working.media for key in catalog.keys_of(path))

    def is_file_changed(self, frame_key: FrameKey, stored: StoredResult) -> bool:
        """
        Whether the media file of a result was replaced since the picture was recognized.

        Parameters
        ----------
        frame_key : FrameKey
            Recognized picture.
        stored : StoredResult
            Its result.

        Returns
        -------
        bool
            False for a file not read yet or out of reach, such as one on a disconnected drive.
        """
        return self._working.file_stamps.get(frame_key.path, stored.media_stamp) != stored.media_stamp

    def change_check(self, profile: ModelProfile) -> Callable[[FrameKey, StoredResult], ResultChange]:
        """
        Tell what changed since pictures were recognized with a profile.

        The classes, the drawings and the stamps of the files are taken as they are now, so the check can be used on
        another thread.

        Parameters
        ----------
        profile : ModelProfile
            Profile of the results.

        Returns
        -------
        Callable[[FrameKey, StoredResult], ResultChange]
            Change of a picture since its given result.
        """
        current_of: Callable[[FrameKey], PromptSignature] = self.signature_for(profile)
        stamps: dict[Path, MediaStamp] = dict(self._working.file_stamps)

        def change_of(frame_key: FrameKey, stored: StoredResult) -> ResultChange:
            current: PromptSignature = current_of(frame_key).for_query_kinds(profile.query_kinds)
            is_file_changed: bool = stamps.get(frame_key.path, stored.media_stamp) != stored.media_stamp
            return ResultChange(PromptChange.between(stored.signature, current), is_file_changed)

        return change_of

    def change_basis(self, item: MediaItem) -> ChangeBasis:
        """
        Gather what ``change_check`` compares the results of one file with.

        Parameters
        ----------
        item : MediaItem
            Open image or video.

        Returns
        -------
        ChangeBasis
            Equal to an earlier one while every unchanged result of the file is as outdated as it was.
        """
        return ChangeBasis(
            item=item,
            profile=self._working.shown_profile,
            class_signature=self._workbench.class_signature,
            drawings=self._workbench.picture_board.prompts.get_media_prompt(item.path),
            stamp=self._working.file_stamps.get(item.path),
        )

    def kept_count_preparation(self) -> Callable[[], None] | None:
        """
        Gather the results whose kept findings ``media_statuses`` would count one by one, as after another minimum.

        Returns
        -------
        Callable[[], None] | None
            Counts them, on any thread; ``None`` when few are left and ``media_statuses`` answers promptly.
        """
        catalog: ResultCatalog | None = self.shown_catalog()
        profile: ModelProfile | None = self._working.shown_profile
        if catalog is None or profile is None:
            return None
        return self._kept_counters[profile].preparation(catalog, self._review.review_filter, self._working.media)

    def media_statuses(self) -> dict[Path, MediaStatus]:
        """
        Recognition state of every open file with the shown profile.

        Returns
        -------
        dict[Path, MediaStatus]
            Status per file in list order.
        """
        catalog: ResultCatalog | None = self.shown_catalog()
        profile: ModelProfile | None = self._working.shown_profile
        if catalog is None or profile is None:
            return {
                path: self._status_of(FileCoverage(len(self.expected_keys(item)), 0, 0, 0), 0)
                for path, item in self._working.media.items()
            }
        coverage_of: Callable[[MediaItem], FileCoverage] = self._coverage_counter(profile, catalog)
        kept_count_of: Callable[[Path], int] = self._kept_counters[profile].counter(catalog, self._review.review_filter)
        return {
            path: self._status_of(coverage_of(item), kept_count_of(path)) for path, item in self._working.media.items()
        }

    def profile_summaries(self) -> tuple[ProfileSummary, ...]:
        """
        Progress and counts of every stored profile of the current task over the open media.

        Returns
        -------
        tuple[ProfileSummary, ...]
            Summaries in the order the profiles were added.
        """
        self._forget_removed_profiles()
        return tuple(self._summary_of(profile) for profile in self.task_profiles())

    def analysis_snapshot(self) -> AnalysisSnapshot | None:
        """
        Take what the statistics of the shown results and their comparison are computed from, as it is now.

        Results of files replaced since are left out, as they are from exports.

        Returns
        -------
        AnalysisSnapshot | None
            Results over the open media, to be analyzed on another thread; ``None`` while no results are shown.
        """
        shown: ResultCatalog | None = self.shown_catalog()
        if shown is None:
            return None
        compared: ResultCatalog | None = self.compared_catalog()
        frame_keys: tuple[FrameKey, ...] = self.recognized_keys(shown)
        expected_keys: set[FrameKey] = {
            key for item in self._working.media.values() for key in self.expected_keys(item)
        }
        return AnalysisSnapshot(
            task=self._settings.task,
            shown=self._unreplaced_results(shown, frame_keys),
            compared=None if compared is None else self._unreplaced_results(compared, frame_keys),
            class_names=self._workbench.class_names,
            review_filter=self._review.review_filter,
            picture_count=len(expected_keys.union(frame_keys)),
        )

    def outdated_keys(self, profile: ModelProfile, frame_keys: tuple[FrameKey, ...]) -> dict[FrameKey, ResultChange]:
        """
        Pictures whose result of a profile was recognized with other classes or before their file was replaced.

        Parameters
        ----------
        profile : ModelProfile
            Profile of the results.
        frame_keys : tuple[FrameKey, ...]
            Pictures to check, usually the ``recognized_keys`` of the catalog of the profile.

        Returns
        -------
        dict[FrameKey, ResultChange]
            What changed for every outdated picture, in the order of ``frame_keys``.
        """
        catalog: ResultCatalog | None = self.catalog_of(profile)
        if catalog is None:
            return {}
        change_of: Callable[[FrameKey, StoredResult], ResultChange] = self.change_check(profile)
        return {
            frame_key: change
            for frame_key, stored in self._stored_results(catalog, frame_keys).items()
            if not (change := change_of(frame_key, stored)).is_unchanged
        }

    def up_to_date_check(self, profile: ModelProfile | None) -> Callable[[FrameKey], bool]:
        """
        Whether pictures have an up-to-date result of a profile.

        Parameters
        ----------
        profile : ModelProfile | None
            Profile of the results; ``None`` finds nothing up to date.

        Returns
        -------
        Callable[[FrameKey], bool]
            True for a picture of an unchanged file recognized with what the classes and drawings query on it now.
        """
        if profile is None or profile not in self._library:
            return lambda frame_key: False
        catalog: ResultCatalog = self._library.catalog_of(profile)
        current_of: Callable[[FrameKey], PromptSignature] = self.signature_for(profile)

        narrowed_signatures: dict[PromptSignature, PromptSignature] = {}
        unchanged_pairs: dict[tuple[PromptSignature, PromptSignature], bool] = {}

        def is_up_to_date(frame_key: FrameKey) -> bool:
            stored: StoredResult | None = catalog.stored_of(frame_key)
            if stored is None or self.is_file_changed(frame_key, stored):
                return False
            current: PromptSignature = current_of(frame_key)
            narrowed: PromptSignature | None = narrowed_signatures.get(current)
            if narrowed is None:
                narrowed = current.for_query_kinds(profile.query_kinds)
                narrowed_signatures[current] = narrowed
            pair: tuple[PromptSignature, PromptSignature] = (stored.signature, narrowed)
            is_unchanged: bool | None = unchanged_pairs.get(pair)
            if is_unchanged is None:
                is_unchanged = PromptChange.between(stored.signature, narrowed).is_unchanged
                unchanged_pairs[pair] = is_unchanged
            return is_unchanged

        return is_up_to_date

    def settled_check(self, profile: ModelProfile) -> Callable[[FrameKey], bool]:
        """
        Whether pictures need no recognition with a profile.

        Parameters
        ----------
        profile : ModelProfile
            Profile to recognize with.

        Returns
        -------
        Callable[[FrameKey], bool]
            True for a picture with an up-to-date result, or, for a model taking object marks only, without marks and
            without a result.
        """
        is_up_to_date: Callable[[FrameKey], bool] = self.up_to_date_check(profile)
        if profile.query_kinds != frozenset({QueryKind.MARK}):
            return is_up_to_date
        prompts: PicturePrompts = self._workbench.picture_board.prompts
        catalog: ResultCatalog | None = self.catalog_of(profile)

        def is_settled(frame_key: FrameKey) -> bool:
            if is_up_to_date(frame_key):
                return True
            is_marked: bool = bool(prompts.relevant_to(frame_key, profile.is_sequential).marks)
            return not is_marked and (catalog is None or frame_key not in catalog)

        return is_settled

    def pending_keys(self, profile: ModelProfile, media: Iterable[MediaItem]) -> tuple[FrameKey, ...]:
        """
        List the expected pictures of some files that need recognition with a profile.

        Parameters
        ----------
        profile : ModelProfile
            Profile to recognize with.
        media : Iterable[MediaItem]
            Open files.

        Returns
        -------
        tuple[FrameKey, ...]
            Pictures not settled, in media and frame order.
        """
        is_settled: Callable[[FrameKey], bool] = self.settled_check(profile)
        return tuple(key for item in media for key in self.expected_keys(item) if not is_settled(key))

    def catalog_of(self, profile: ModelProfile | None) -> ResultCatalog | None:
        """
        Results of one profile.

        Parameters
        ----------
        profile : ModelProfile | None
            Profile asked about.

        Returns
        -------
        ResultCatalog | None
            ``None`` when no profile is given or none of its results are stored.
        """
        if profile is None or profile not in self._library:
            return None
        return self._library.catalog_of(profile)

    def profile_of_key(self, key: str) -> ModelProfile:
        """
        Name the stored profile a view refers to by its key.

        Parameters
        ----------
        key : str
            ``ModelProfile.key`` sent by a view.

        Returns
        -------
        ModelProfile
            The stored profile.

        Raises
        ------
        KeyError
            If no stored profile has the key.
        """
        return self._library.profile_of_key(key)

    @staticmethod
    def _stored_results(catalog: ResultCatalog, frame_keys: Iterable[FrameKey]) -> dict[FrameKey, StoredResult]:
        return {key: stored for key in frame_keys if (stored := catalog.stored_of(key)) is not None}

    def _unreplaced_results(
        self, catalog: ResultCatalog, frame_keys: Iterable[FrameKey]
    ) -> dict[FrameKey, StoredResult]:
        return {
            key: stored
            for key, stored in self._stored_results(catalog, frame_keys).items()
            if not self.is_file_changed(key, stored)
        }

    def _summary_of(self, profile: ModelProfile) -> ProfileSummary:
        catalog: ResultCatalog = self._library.catalog_of(profile)
        coverage_of: Callable[[MediaItem], FileCoverage] = self._coverage_counter(profile, catalog)
        coverages: list[FileCoverage] = [coverage_of(item) for item in self._working.media.values()]
        # Only the label mode decides which findings are listed, so moving a minimum keeps these counts.
        listing: ReviewFilter = ReviewFilter(
            ClassThresholds(), DuplicateSuppression(), self._review.filter_of(profile.task).label_mode
        )
        finding_count_of: Callable[[Path], int] = self._listed_counters[profile].counter(catalog, listing)
        return ProfileSummary(
            profile=profile,
            file_count=len(coverages),
            done_file_count=sum(1 for coverage in coverages if coverage.stored_count == coverage.expected_count),
            expected_frame_count=sum(coverage.expected_count for coverage in coverages),
            recognized_frame_count=sum(coverage.stored_count for coverage in coverages),
            outdated_count=sum(coverage.outdated_count for coverage in coverages),
            finding_count=sum(map(finding_count_of, self._working.media)),
            median_inference_seconds=catalog.median_inference_seconds,
        )

    def _coverage_counter(self, profile: ModelProfile, catalog: ResultCatalog) -> Callable[[MediaItem], FileCoverage]:
        prompts: PicturePrompts = self._workbench.picture_board.prompts
        failures: frozenset[FrameKey] = self._planner.failures_of(profile)
        is_up_to_date: Callable[[FrameKey], bool] = self.up_to_date_check(profile)
        coverages: FileCache[CoverageContext, CoverageVersion, FileCoverage] = self._coverages[profile]
        coverages.use(
            (
                catalog,
                self._settings.sampling,
                self._workbench.class_signature,
                profile.query_kinds,
                profile.is_sequential,
                failures,
            )
        )

        def count(item: MediaItem) -> FileCoverage:
            expected: tuple[FrameKey, ...] = self.expected_keys(item)
            stored: list[FrameKey] = [key for key in expected if key in catalog]
            recognized_count: int = sum(map(is_up_to_date, stored))
            failed_count: int = sum(1 for key in expected if key in failures and key not in catalog) if failures else 0
            is_file_changed: bool = any(
                self.is_file_changed(key, result) for key in stored if (result := catalog.stored_of(key)) is not None
            )
            return FileCoverage(
                len(expected), recognized_count, len(stored) - recognized_count, failed_count, is_file_changed
            )

        def coverage_of(item: MediaItem) -> FileCoverage:
            version: CoverageVersion = (
                item,
                catalog.revision_of(item.path),
                prompts.get_media_prompt(item.path),
                self._working.file_stamps.get(item.path),
            )
            return coverages.value_of(item.path, version, lambda: count(item))

        return coverage_of

    def _forget_removed_profiles(self) -> None:
        for caches in (self._coverages, self._kept_counters, self._listed_counters):
            for profile in [profile for profile in caches if profile not in self._library]:
                del caches[profile]

    @staticmethod
    def _status_of(coverage: FileCoverage, kept_count: int) -> MediaStatus:
        return MediaStatus(
            state=MediaState.of_counts(
                coverage.expected_count, coverage.recognized_count, coverage.outdated_count, coverage.failed_count
            ),
            expected_count=coverage.expected_count,
            recognized_count=coverage.recognized_count,
            outdated_count=coverage.outdated_count,
            failed_count=coverage.failed_count,
            is_file_changed=coverage.is_file_changed,
            kept_count=kept_count,
        )
