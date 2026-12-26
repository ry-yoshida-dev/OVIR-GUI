from dataclasses import replace
from pathlib import Path

import pytest

from ovir_gui.data_types import ImageSize
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptClass, PromptSignature, QueriedClass
from ovir_gui.result_library import ResultCatalog, StoredResult
from ovir_gui.results import ClassScore, FrameResult, PixelBox, RecognitionTask, RecognizedInstance
from ovir_gui.workspace.review.picture_rejections import PictureRejections

PICTURE = FrameKey(Path("/media/street.png"))
STAMP = MediaStamp(1, 1)


class TestCarriedRejections:
    """
    What the user rejected stays rejected when the picture is recognized again, as long as it is found again.
    """

    @staticmethod
    def _found(name: str, left: float, prompt: str | None = None) -> RecognizedInstance:
        return RecognizedInstance(name, prompt or name, 0.8, PixelBox(left, 0.0, left + 100.0, 100.0), None)

    @staticmethod
    def _detection(*instances: RecognizedInstance) -> FrameResult:
        return FrameResult(task=RecognitionTask.DETECTION, image_size=ImageSize(1000, 100), instances=instances)

    @staticmethod
    def _rejected_after(first: FrameResult, rejected: set[int], second: FrameResult, stamp: MediaStamp) -> set[int]:
        catalog: ResultCatalog = ResultCatalog()
        catalog.record(PICTURE, first, PromptSignature(()), STAMP)
        catalog.set_accepted(PICTURE, rejected, False)
        catalog.record(PICTURE, second, PromptSignature(()), stamp)
        stored: StoredResult | None = catalog.stored_of(PICTURE)
        assert stored is not None
        return set(stored.rejected_indices)

    def test_rejected_object_is_found_again_among_others(self) -> None:
        first: FrameResult = self._detection(self._found("car", 0), self._found("car", 300))
        second: FrameResult = self._detection(
            self._found("dog", 300), self._found("car", 600), self._found("car", 310), self._found("car", 5)
        )
        assert self._rejected_after(first, {1}, second, STAMP) == {2}

    def test_accepted_object_beside_a_rejected_one_stays_accepted(self) -> None:
        first: FrameResult = self._detection(self._found("car", 0), self._found("car", 20))
        assert self._rejected_after(first, {1}, self._detection(self._found("car", 1)), STAMP) == set()
        assert self._rejected_after(first, {1}, first, STAMP) == {1}

    def test_renamed_class_keeps_its_rejections(self) -> None:
        first: FrameResult = self._detection(self._found("car", 0, "sedan"))
        assert self._rejected_after(first, {0}, self._detection(self._found("vehicle", 0, "sedan")), STAMP) == {0}
        drawn: FrameResult = self._detection(self._found("car", 0, PromptClass.EXEMPLAR_LABEL))
        other: FrameResult = self._detection(self._found("dog", 0, PromptClass.EXEMPLAR_LABEL))
        assert self._rejected_after(drawn, {0}, other, STAMP) == set()

    def test_object_left_of_a_rejected_duplicate_stays_accepted(self) -> None:
        first: FrameResult = self._detection(self._found("car", 0), self._found("car", 20))
        assert self._rejected_after(first, {1}, self._detection(self._found("car", 18)), STAMP) == set()

    @staticmethod
    def _signature(*names: str) -> PromptSignature:
        return PromptSignature(tuple(QueriedClass(name, frozenset({name}), frozenset()) for name in names))

    def _record(self, catalog: ResultCatalog, *names: str) -> None:
        instances: list[RecognizedInstance] = [self._found(name, 0) for name in names]
        catalog.record(PICTURE, self._detection(*instances), self._signature(*names), STAMP)

    @staticmethod
    def _rejected_names(catalog: ResultCatalog) -> set[str]:
        stored: StoredResult | None = catalog.stored_of(PICTURE)
        assert stored is not None
        return {stored.result.instances[index].class_name for index in stored.rejected_indices}

    def test_class_queried_by_its_name_keeps_its_rejections_when_renamed(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        self._record(catalog, "car", "dog")
        catalog.set_accepted(PICTURE, {0}, False)
        catalog.renames.add("car", "auto")
        catalog.renames.add("auto", "vehicle")
        self._record(catalog, "vehicle", "dog")
        assert self._rejected_names(catalog) == {"vehicle"}
        # Undone, and another class given the name in between.
        catalog.renames.add("vehicle", "car")
        self._record(catalog, "car", "vehicle")
        assert self._rejected_names(catalog) == {"vehicle"}

    def test_rejections_return_with_their_removed_class(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        self._record(catalog, "car", "dog", "bus")
        catalog.set_accepted(PICTURE, {0, 1}, False)
        self._record(catalog, "dog", "bus")
        assert self._rejected_names(catalog) == {"dog"}
        catalog.set_accepted(PICTURE, {0}, True)
        self._record(catalog, "bus")
        self._record(catalog, "dog", "bus")
        assert self._rejected_names(catalog) == set()
        self._record(catalog, "car", "dog", "bus")
        assert self._rejected_names(catalog) == {"car"}
        catalog.set_accepted(PICTURE, {0}, True)
        self._record(catalog, "car", "dog", "bus")
        assert self._rejected_names(catalog) == set()

    def test_forgotten_result_takes_the_withheld_rejections_with_it(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        self._record(catalog, "car", "dog")
        catalog.set_accepted(PICTURE, {0}, False)
        self._record(catalog, "dog")
        catalog.remove(PICTURE)
        self._record(catalog, "car", "dog")
        assert self._rejected_names(catalog) == set()

    def test_undone_rejection_does_not_return_with_its_class(self) -> None:
        catalog: ResultCatalog = ResultCatalog()
        self._record(catalog, "car", "dog")
        accepted: StoredResult | None = catalog.stored_of(PICTURE)
        assert accepted is not None
        catalog.set_accepted(PICTURE, {0}, False)
        self._record(catalog, "dog")
        catalog.withhold_rejections_of(PICTURE, accepted)
        self._record(catalog, "car", "dog")
        assert self._rejected_names(catalog) == set()

    def test_replaced_file_starts_anew(self) -> None:
        first: FrameResult = self._detection(self._found("car", 0))
        assert self._rejected_after(first, {0}, first, MediaStamp(2, 2)) == set()

    def test_rejected_class_of_a_classification_is_found_by_name(self) -> None:
        def scored(*names: str) -> FrameResult:
            return FrameResult(
                task=RecognitionTask.CLASSIFICATION,
                image_size=ImageSize(1000, 100),
                class_scores=tuple(ClassScore(name, 0.5, 0.0, name, None, None) for name in names),
            )

        assert self._rejected_after(scored("cat", "dog"), {1}, scored("dog", "bird", "cat"), STAMP) == {0}

    @pytest.mark.parametrize(("before", "after"), [(frozenset[int](), {0}), ({0}, frozenset[int]())])
    def test_change_applies_to_the_picture_recognized_again(
        self, before: set[int] | frozenset[int], after: set[int] | frozenset[int]
    ) -> None:
        reviewed: StoredResult = StoredResult(
            self._detection(self._found("car", 0)), PromptSignature(()), STAMP, frozenset(before)
        )
        again: StoredResult = replace(reviewed, result=self._detection(self._found("dog", 500), self._found("car", 2)))
        applied: StoredResult = PictureRejections(reviewed, frozenset(before), frozenset(after)).applied_to(again)
        assert applied.rejected_indices == {index + 1 for index in after}
