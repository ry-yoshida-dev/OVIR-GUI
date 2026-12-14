from typing import cast
from unittest.mock import MagicMock

from ovir_gui.inference import RecognitionModel, RecognizerSession
from ovir_gui.prompting import LabeledPrompt


class TestRecognizerSession:
    """
    Loading a model ahead of its first pictures.
    """

    def test_first_pictures_after_loading_ahead_report_the_load(self) -> None:
        model: MagicMock = MagicMock(spec=RecognitionModel)
        model.loading_signature.return_value = ("weights",)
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
