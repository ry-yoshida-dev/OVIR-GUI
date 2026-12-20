import asyncio
import threading
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock

import numpy as np
import pytest

from ovir_gui.analysis import AnalysisSnapshot, ResultStatistics
from ovir_gui.analysis.instance_matcher import InstanceMatcher
from ovir_gui.analysis.overlapping_pairs import OverlappingPairs
from ovir_gui.data_types import ImageSize
from ovir_gui.media import FrameKey, MediaStamp
from ovir_gui.prompting import PromptSignature
from ovir_gui.result_library import StoredResult
from ovir_gui.results import FrameResult, InstanceMask, PixelBox, RecognitionTask, RecognizedInstance
from ovir_gui.review import ClassThresholds, DuplicateSuppression, ReviewFilter
from ovir_gui.web.payloads.statistics_view_builder import StatisticsViewBuilder
from ovir_gui.workspace import Workspace


def masked_instance(generator: np.random.Generator) -> RecognizedInstance:
    dense = np.zeros((60, 80), dtype=np.bool_)
    left, top = generator.integers(0, 40), generator.integers(0, 30)
    width, height = generator.integers(5, 40), generator.integers(5, 30)
    dense[top : top + height, left : left + width] = True
    dense[top : top + height // 2, left : left + width // 2] = generator.random() < 0.5
    mask: InstanceMask | None = InstanceMask.from_dense(dense)
    assert mask is not None
    return RecognizedInstance("car", "car", 0.5, mask.box, mask)


def boxed_instance(generator: np.random.Generator) -> RecognizedInstance:
    left, top, width, height = (generator.random(4) * (40.0, 30.0, 40.0, 30.0)).tolist()
    return RecognizedInstance("car", "car", 0.5, PixelBox(left, top, left + width, top + height))


class TestInstanceMatcher:
    """
    Comparing every pair at once finds the pairs that comparing them one by one finds.
    """

    @pytest.mark.parametrize("seed", range(5))
    def test_pairs_equal_those_compared_one_by_one(self, seed: int) -> None:
        generator: np.random.Generator = np.random.default_rng(seed)
        first, second = (
            [masked_instance(generator) for _ in range(12)] + [boxed_instance(generator) for _ in range(12)]
            for _ in range(2)
        )
        expected: list[tuple[int, int, float]] = []
        for first_index, one in enumerate(first):
            for second_index, other in enumerate(second):
                overlap: float = (
                    one.mask.intersection_over_union(other.mask)
                    if one.mask is not None and other.mask is not None
                    else one.box.intersection_over_union(other.box)
                )
                if overlap >= 0.3:
                    expected.append((first_index, second_index, overlap))
        pairs: OverlappingPairs = InstanceMatcher(0.3).overlapping(first, second, np.ones((24, 24), dtype=np.bool_))
        found: list[tuple[int, int, float]] = list(
            zip(pairs.first_indices.tolist(), pairs.second_indices.tolist(), pairs.overlaps.tolist(), strict=True)
        )
        assert expected
        assert found == expected

    def test_each_instance_joins_one_pair_from_the_most_overlapping(self) -> None:
        first: list[RecognizedInstance] = [
            RecognizedInstance("car", "car", 0.5, PixelBox(left, 0.0, left + 10.0, 10.0)) for left in (0.0, 2.0)
        ]
        second: list[RecognizedInstance] = [RecognizedInstance("car", "car", 0.5, PixelBox(2.0, 0.0, 12.0, 10.0))]
        pairs: OverlappingPairs = InstanceMatcher().matched(first, second, np.ones((2, 1), dtype=np.bool_))
        assert (pairs.first_indices.tolist(), pairs.second_indices.tolist()) == ([1], [0])


class TestStatisticsView:
    """
    Statistics are computed away from the event loop, from the results as they were when asked.
    """

    def test_statistics_are_computed_on_another_thread(self, monkeypatch: pytest.MonkeyPatch) -> None:
        stored: StoredResult = StoredResult(
            result=FrameResult(
                task=RecognitionTask.DETECTION,
                image_size=ImageSize(100, 100),
                instances=(RecognizedInstance("car", "car", 0.9, PixelBox(0.0, 0.0, 10.0, 10.0)),),
            ),
            signature=PromptSignature(()),
            media_stamp=MediaStamp(0, 0),
        )
        workspace: MagicMock = MagicMock(spec=Workspace)
        workspace.task = RecognitionTask.DETECTION
        workspace.compared_profile = None
        workspace.read_model.analysis_snapshot.return_value = AnalysisSnapshot(
            task=RecognitionTask.DETECTION,
            shown={FrameKey(Path("/media/first.png")): stored},
            compared=None,
            class_names=("car",),
            review_filter=ReviewFilter(ClassThresholds(), DuplicateSuppression()),
            picture_count=1,
        )
        workspace.shown_profile.label = "detector"
        threads: list[int] = []
        analyze = AnalysisSnapshot.statistics

        def recorded(snapshot: AnalysisSnapshot) -> ResultStatistics:
            threads.append(threading.get_ident())
            return analyze(snapshot)

        monkeypatch.setattr(AnalysisSnapshot, "statistics", recorded)
        document = asyncio.run(StatisticsViewBuilder.statistics(cast(Workspace, workspace)))
        assert threads != [threading.get_ident()]
        assert document["model"] == "detector"
        statistics = document["statistics"]
        assert isinstance(statistics, dict)
        assert (statistics["picture_count"], statistics["recognized_count"], statistics["kept_count"]) == (1, 1, 1)
        assert document["comparison"] is None
