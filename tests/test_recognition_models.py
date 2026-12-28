from dataclasses import replace
from unittest.mock import MagicMock

import pytest
from open_vocabulary_segmentation.backends.box_prompted import BoxPromptedSegmenter

from ovir_gui.inference import (
    DeviceAvailability,
    ModelSelection,
    ModelSelector,
    ModelSetup,
    ObjectTrackingModel,
    PresetCatalog,
    RecognitionModel,
    SegmentationModel,
)
from ovir_gui.inference.models.segmentation.recognizer import SegmentationRecognizer
from ovir_gui.results import RecognitionTask


class TestRecognitionModels:
    """
    Settings reach every part of a loaded model, and a setting a model does not read is not offered.
    """

    @pytest.fixture
    def selector(self) -> ModelSelector:
        return ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect())

    def test_batch_size_reaches_the_segmenter_masking_the_boxes(
        self, selector: ModelSelector, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        segmenter: MagicMock = MagicMock(spec=BoxPromptedSegmenter)
        segmenter.box_detector = MagicMock()
        segmenter.mask_segmenter = MagicMock()
        monkeypatch.setattr(
            "ovir_gui.inference.models.segmentation.recognizer.load_segmenter", lambda settings: segmenter
        )
        setup: ModelSetup = selector.preset_setup(RecognitionTask.SEGMENTATION, "sam2", "hiera_tiny")
        model: RecognitionModel = selector.model_of(replace(setup, overrides=setup.overrides.with_batch_size(2)))
        assert isinstance(model, SegmentationModel)
        recognizer: SegmentationRecognizer = SegmentationRecognizer(model)
        recognizer.adopt(selector.model_of(replace(setup, overrides=setup.overrides.with_batch_size(8))))
        assert segmenter.settings.execution.batch_size == 8
        assert segmenter.box_detector.settings.execution.batch_size == 8
        assert segmenter.mask_segmenter.settings.execution.batch_size == 8

    def test_mask_generation_offers_no_batch_size(self, selector: ModelSelector) -> None:
        usages = selector.usages_of("sam2", "hiera_tiny")
        backend: str = next(backend for usage, backend in usages.items() if usage.target.value == "everything")
        selection: ModelSelection = selector.preset_setup(
            RecognitionTask.SEGMENTATION, backend, "hiera_tiny"
        ).as_selection()
        assert selector.validated(selector.setup_of(replace(selection, batch_size=8))).as_selection().batch_size is None

    def test_presence_is_checked_before_the_preset(self) -> None:
        with pytest.raises(ValueError, match="minimum_presence"):
            _ = ObjectTrackingModel(MagicMock(), MagicMock(), 1.5)
