from collections.abc import Callable, Iterable
from pathlib import Path
from random import Random

import numpy as np
import pytest

from ovir_gui.data_types import ImageSize
from ovir_gui.inference import ModelProfile
from ovir_gui.media import FrameKey, MediaItem, MediaKind, MediaStamp, VideoInfo, VideoSampling
from ovir_gui.prompting import ExemplarBox, FramePrompt, ObjectMark, PicturePrompts, PromptSignature, QueryKind
from ovir_gui.result_library import ResultCatalog, ResultLibrary
from ovir_gui.results import (
    ClassScore,
    FrameResult,
    InstanceMask,
    LabelMode,
    PixelBox,
    RecognitionTask,
    RecognizedInstance,
)
from ovir_gui.review import ClassThresholds, DuplicateSuppression
from ovir_gui.storage import ClassSet
from ovir_gui.vocabulary import ClassDefinition
from ovir_gui.workspace import (
    BackgroundPlanner,
    ClassWorkbench,
    RecognitionSettings,
    ResultReadModel,
    ReviewSettings,
    StatusNotifier,
    WorkingState,
    WorkspaceStores,
)
from ovir_gui.workspace.counting.finding_counter import FindingCounter


class TestResultReadModelCache:
    """
    Counts kept between questions equal those of a read model asked for the first time, whatever changed in between.
    """

    EDIT_COUNT: int = 400
    SIZE: ImageSize = ImageSize(64, 48)
    CLASS_NAMES: tuple[str, ...] = ("person", "car", "dog")
    TASKS: tuple[RecognitionTask, ...] = (
        RecognitionTask.CLASSIFICATION,
        RecognitionTask.DETECTION,
        RecognitionTask.SEGMENTATION,
    )

    @pytest.fixture(autouse=True)
    def open_media(self, tmp_path: Path) -> None:
        stores: WorkspaceStores = WorkspaceStores.in_directory(tmp_path)
        self.items: list[MediaItem] = [MediaItem.image(Path(f"/media/{index}.png")) for index in range(5)]
        self.items += [
            MediaItem(Path(f"/media/{name}.mp4"), MediaKind.VIDEO, VideoInfo(12, 10.0, self.SIZE)) for name in "ab"
        ]
        self.working: WorkingState = WorkingState()
        self.working.media = {item.path: item for item in self.items}
        self.settings: RecognitionSettings = RecognitionSettings(RecognitionTask.DETECTION)
        self.library: ResultLibrary = ResultLibrary()
        self.review: ReviewSettings = ReviewSettings(
            stores.class_threshold_store,
            stores.duplicate_suppression_store,
            stores.label_mode_store,
            self.settings,
            StatusNotifier(),
        )
        self.workbench: ClassWorkbench = ClassWorkbench(stores.class_set_store, self.settings, self.review.rename_class)
        for task in RecognitionTask:
            classes: ClassSet = ClassSet(tuple(ClassDefinition.named(name) for name in self.CLASS_NAMES))
            self.workbench.restore(task, classes, PicturePrompts())
        self.planner: BackgroundPlanner = BackgroundPlanner()
        self.profiles: list[ModelProfile] = [
            self._profile_of(RecognitionTask.CLASSIFICATION, frozenset({QueryKind.TEXT}), False),
            self._profile_of(RecognitionTask.DETECTION, frozenset({QueryKind.TEXT}), False),
            self._profile_of(RecognitionTask.DETECTION, frozenset({QueryKind.TEXT, QueryKind.EXEMPLAR}), False),
            self._profile_of(RecognitionTask.SEGMENTATION, frozenset({QueryKind.MARK}), False),
            self._profile_of(RecognitionTask.SEGMENTATION, frozenset({QueryKind.MARK}), True),
        ]
        self.read_model: ResultReadModel = self._new_read_model()

    @pytest.mark.parametrize("seed", range(4))
    def test_kept_counts_equal_fresh_ones(self, seed: int) -> None:
        random: Random = Random(seed)
        for _ in range(self.EDIT_COUNT):
            edit: str = self._change_something(random)
            fresh: ResultReadModel = self._new_read_model()
            assert self.read_model.media_statuses() == fresh.media_statuses(), edit
            assert self.read_model.profile_summaries() == fresh.profile_summaries(), edit

    @pytest.mark.parametrize("seed", range(4))
    def test_counting_ahead_gives_the_same_counts(self, seed: int, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(FindingCounter, "PROMPT_COUNT_LIMIT", 0)
        random: Random = Random(seed)
        counted_count: int = 0
        late: Callable[[], None] | None = None
        for _ in range(self.EDIT_COUNT):
            edit: str = self._change_something(random)
            count: Callable[[], None] | None = self.read_model.kept_count_preparation()
            if late is not None:
                late()  # Ends after something else changed.
                late = None
            if count is not None and random.random() < 0.5:
                late = count
            elif count is not None:
                count()
                counted_count += 1
                assert self.read_model.kept_count_preparation() is None
            assert self.read_model.media_statuses() == self._new_read_model().media_statuses(), edit
        assert counted_count > 0

    @pytest.mark.parametrize("seed", range(4))
    def test_drawings_are_found_as_by_a_scan(self, seed: int) -> None:
        random: Random = Random(seed)
        for _ in range(self.EDIT_COUNT):
            self._edit_drawings(random)
            prompts: PicturePrompts = self.workbench.picture_board.prompts
            key: FrameKey = self._any_key(random)
            assert prompts.get_frame_prompt(key) == FramePrompt(
                tuple(box for box in prompts.exemplars if box.frame_key == key),
                self._in_frame_order(mark for mark in prompts.marks if mark.frame_key == key),
            )
            assert prompts.get_media_prompt(key.path) == FramePrompt(
                tuple(box for box in prompts.exemplars if box.frame_key.path == key.path),
                self._in_frame_order(mark for mark in prompts.marks if mark.frame_key.path == key.path),
            )

    @staticmethod
    def _in_frame_order(marks: Iterable[ObjectMark]) -> tuple[ObjectMark, ...]:
        return tuple(sorted(marks, key=lambda mark: (mark.frame_key.frame_index or 0, mark.object_id)))

    def _change_something(self, random: Random) -> str:
        edit: str = random.choices(
            ["result", "review", "failure", "class", "drawing", "criteria", "sampling", "media", "task", "removal"],
            [12, 4, 2, 2, 5, 3, 1, 2, 2, 1],
        )[0]
        task_profiles: list[ModelProfile] = [item for item in self.profiles if item.task is self.settings.task]
        profile: ModelProfile = random.choice(task_profiles)
        key: FrameKey = self._any_key(random)
        match edit:
            case "result":
                current: PromptSignature = self.read_model.signature_for(profile)(key)
                result: FrameResult = self._result_of(random, profile.task)
                self.library.record(profile, key, result, current, MediaStamp(0, 0))
            case "review":
                catalog: ResultCatalog = self.library.add(profile)
                if key in catalog:
                    catalog.set_accepted(key, [random.randrange(2)], random.random() < 0.5)
            case "failure":
                if random.random() < 0.3:
                    self.planner.forget_failures()
                else:
                    self.planner.record_failures(profile, [key])
            case "class":
                self._edit_classes(random)
            case "drawing":
                self._edit_drawings(random)
            case "criteria":
                self._edit_criteria(random)
            case "sampling":
                self.settings.sampling = VideoSampling(random.randint(1, 4))
            case "media":
                self.working.media = {
                    item.path: item for item in random.sample(self.items, random.randint(3, len(self.items)))
                }
            case "task":
                self.settings.task = random.choice(self.TASKS)
                self.working.shown_profile = None
            case _:
                self.library.remove(profile)
                if self.working.shown_profile == profile:
                    self.working.shown_profile = None
        if edit != "removal" and random.random() < 0.3:
            self.working.shown_profile = random.choice(
                [item for item in self.profiles if item.task is self.settings.task]
            )
        return edit

    def _edit_classes(self, random: Random) -> None:
        if random.random() < 0.5:
            names: list[str] = random.sample(self.CLASS_NAMES, random.randint(1, 3))
            self.workbench.set_classes([ClassDefinition.named(name) for name in names])
            return
        index: int = random.randrange(len(self.workbench.classes))
        taken: tuple[str, ...] = self.workbench.class_names
        free: list[str] = [name for name in (*self.CLASS_NAMES, "tree") if name not in taken]
        self.workbench.rename_class(index, random.choice(free))

    def _edit_drawings(self, random: Random) -> None:
        key: FrameKey = self._any_key(random)
        name: str = random.choice(self.workbench.class_names)
        match random.randrange(5):
            case 0 | 1:
                box: ExemplarBox = ExemplarBox(key, name, 0.0, 0.0, random.randint(1, 9), 5.0)
                self.workbench.picture_board.edit(key.path, lambda board: board.add_exemplar(box))
            case 2:
                mark: ObjectMark = ObjectMark(key, random.randint(1, 3), name, positive_points=((1.0, 2.0),))
                self.workbench.picture_board.edit(key.path, lambda board: board.set_mark(mark))
            case 3:
                self.workbench.picture_board.edit(key.path, lambda board: board.clear_picture(key))
            case _:
                if self.workbench.picture_board.can_undo(key.path):
                    self.workbench.picture_board.undo(key.path)

    def _edit_criteria(self, random: Random) -> None:
        match random.randrange(3):
            case 0:
                self.review.set_class_thresholds(ClassThresholds(random.random(), {"car": random.random()}))
            case 1:
                self.review.set_duplicate_suppression(DuplicateSuppression(random.random() < 0.7, random.random()))
            case _:
                self.review.set_label_mode(random.choice(list(LabelMode)))

    def _new_read_model(self) -> ResultReadModel:
        return ResultReadModel(self.working, self.settings, self.library, self.workbench, self.review, self.planner)

    def _any_key(self, random: Random) -> FrameKey:
        item: MediaItem = random.choice(self.items)
        return item.key_at(random.randrange(12) if item.is_video else None)

    def _result_of(self, random: Random, task: RecognitionTask) -> FrameResult:
        if task is RecognitionTask.CLASSIFICATION:
            return FrameResult(
                task=task,
                image_size=self.SIZE,
                class_scores=tuple(
                    ClassScore(
                        class_name=name,
                        score=random.random(),
                        logit=0.0,
                        matched_prompt=name,
                        similarity=None,
                        matched_template=None,
                    )
                    for name in self.CLASS_NAMES
                ),
            )
        mask: InstanceMask | None = InstanceMask.from_dense(
            np.ones((self.SIZE.height, self.SIZE.width), dtype=np.bool_)
        )
        return FrameResult(
            task=task,
            image_size=self.SIZE,
            instances=tuple(
                RecognizedInstance(
                    class_name=random.choice(self.CLASS_NAMES),
                    matched_prompt="car",
                    confidence=random.random(),
                    box=PixelBox(float(left), 0.0, left + 20.0, 20.0),
                    mask=mask if task is RecognitionTask.SEGMENTATION else None,
                )
                for left in range(2 + random.randrange(3))
            ),
        )

    @staticmethod
    def _profile_of(task: RecognitionTask, query_kinds: frozenset[QueryKind], is_sequential: bool) -> ModelProfile:
        return ModelProfile(
            task=task,
            backend="test",
            model_name=f"{len(query_kinds)}_{is_sequential}",
            weights_path="test",
            device="cpu",
            precision="fp32",
            options=(),
            query_kinds=query_kinds,
            is_sequential=is_sequential,
        )
