from typing import cast
from unittest.mock import MagicMock

import pytest
import torch

from ovir_gui.inference import DeviceAvailability, DeviceMemoryError, RecognitionModel, RecognizerSession
from ovir_gui.prompting import LabeledPrompt


class TestRecognizerSession:
    """
    Loading a model ahead of its first pictures, and a GPU out of memory told apart from other errors.
    """

    @staticmethod
    def _failing_model(error: Exception) -> RecognitionModel:
        model: MagicMock = MagicMock(spec=RecognitionModel)
        model.loading_signature.return_value = ("weights",)
        model.picture_long_side_limit = None
        model.build_recognizer.return_value.model = model
        model.build_recognizer.return_value.recognize.side_effect = error
        return cast(RecognitionModel, model)

    def test_first_pictures_after_loading_ahead_report_the_load(self) -> None:
        model: MagicMock = MagicMock(spec=RecognitionModel)
        model.loading_signature.return_value = ("weights",)
        model.picture_long_side_limit = None
        model.build_recognizer.return_value.model = model
        model.build_recognizer.return_value.recognize.return_value = []
        requested: RecognitionModel = cast(RecognitionModel, model)
        prompt: LabeledPrompt = cast(LabeledPrompt, MagicMock(spec=LabeledPrompt))
        session: RecognizerSession = RecognizerSession()

        assert not session.is_loaded_for(requested)
        session.load(requested)
        assert session.is_loaded_for(requested)

        assert session.recognize(requested, [], prompt).is_model_reloaded
        assert not session.recognize(requested, [], prompt).is_model_reloaded
        model.build_recognizer.assert_called_once()

    @pytest.mark.parametrize(
        "error",
        [
            torch.cuda.OutOfMemoryError("CUDA out of memory. Tried to allocate 2.00 GiB."),
            RuntimeError("MPS backend out of memory (MPS allocated: 17.00 GB, other allocations: 1.00 GB)."),
        ],
    )
    def test_gpu_out_of_memory_releases_the_memory_and_keeps_the_model(
        self, error: Exception, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        releases: list[None] = []
        monkeypatch.setattr(DeviceAvailability, "release_cached_memory", staticmethod(lambda: releases.append(None)))
        model: RecognitionModel = self._failing_model(error)
        prompt: LabeledPrompt = cast(LabeledPrompt, MagicMock(spec=LabeledPrompt))
        session: RecognizerSession = RecognizerSession()
        session.load(model)
        releases.clear()
        with pytest.raises(DeviceMemoryError, match="out of memory"):
            _ = session.recognize(model, [], prompt)
        assert releases == [None]
        assert session.is_loaded_for(model)

    def test_other_errors_pass_unchanged(self) -> None:
        model: RecognitionModel = self._failing_model(RuntimeError("shape mismatch"))
        prompt: LabeledPrompt = cast(LabeledPrompt, MagicMock(spec=LabeledPrompt))
        with pytest.raises(RuntimeError, match="shape mismatch") as raised:
            _ = RecognizerSession().recognize(model, [], prompt)
        assert not isinstance(raised.value, DeviceMemoryError)
