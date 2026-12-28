from collections.abc import Callable
from dataclasses import replace

from ...media import KeyedPicture
from ...prompting import LabeledPrompt
from ...results import FrameResult
from ..model_hub.offline_switch import HubOfflineSwitch
from ..models.recognition_model import RecognitionModel
from ..models.recognizer import Recognizer


class MarkedObjectRecognizer[ModelT: RecognitionModel]:
    """
    Recognizes the objects marked on the pictures and adds them to the instances of the class queries.

    The model reading the marks is loaded the first time a picture needs it, as it may take about as much memory as
    the model reading the class queries. It loads offline when the model reading the class queries did, as the
    ``RecognizerSession`` tells through ``HubOfflineSwitch.loading_later``.
    """

    def __init__(self, model: ModelT | None, load: Callable[[ModelT], Recognizer[ModelT]]) -> None:
        """
        Prepare without loading the model.

        Parameters
        ----------
        model : ModelT | None
            Settings of the model reading the marks; ``None`` when no marks are taken.
        load : Callable[[ModelT], Recognizer[ModelT]]
            Loads the model.
        """
        self._model: ModelT | None = model
        self._load: Callable[[ModelT], Recognizer[ModelT]] = load
        self._recognizer: Recognizer[ModelT] | None = None

    def adopt(self, model: ModelT | None) -> None:
        """
        Run with other settings of the same model.

        Parameters
        ----------
        model : ModelT | None
            Settings of the same weights; ``None`` releases the model and takes no marks from then on.
        """
        self._model = model
        if model is None:
            self._recognizer = None
        elif self._recognizer is not None:
            self._recognizer.adopt(model)

    def added_to(self, result: FrameResult, picture: KeyedPicture, prompt: LabeledPrompt) -> FrameResult:
        """
        Add the marked objects of a picture to the instances of its class queries.

        Parameters
        ----------
        result : FrameResult
            Instances of the class queries.
        picture : KeyedPicture
            Recognized picture.
        prompt : LabeledPrompt
            Prompt holding the marks.

        Returns
        -------
        FrameResult
            Every instance by descending confidence; ``result`` itself when no marks are taken.
        """
        if self._model is None:
            return result
        if self._recognizer is None:
            with HubOfflineSwitch.for_later_loading():
                self._recognizer = self._load(self._model)
        marked: FrameResult = self._recognizer.recognize([picture], prompt)[0]
        return replace(
            result,
            instances=tuple(sorted((*result.instances, *marked.instances), key=lambda instance: -instance.confidence)),
        )
