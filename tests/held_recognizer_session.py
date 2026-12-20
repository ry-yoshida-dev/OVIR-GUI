from collections.abc import Sequence
from threading import Event

from fake_recognizer_session import FakeRecognizerSession

from ovir_gui.inference import DeviceMemoryError, RecognitionModel, RecognitionOutcome
from ovir_gui.media import KeyedPicture
from ovir_gui.prompting import LabeledPrompt


class HeldRecognizerSession(FakeRecognizerSession):
    """
    Fake session whose recognitions wait while ``gate`` is cleared, and fail for the model presets given an error.

    With a ``memory_limit``, a GPU holding only that many pictures is faked: more pictures at a time raise
    ``DeviceMemoryError``. ``batch_sizes`` keeps the number of pictures of every call, failed or not.
    """

    def __init__(self) -> None:
        super().__init__()
        self.gate: Event = Event()
        self.gate.set()
        self.started: Event = Event()
        self.errors: dict[str, Exception] = {}
        self.memory_limit: int | None = None
        self.batch_sizes: list[int] = []

    def recognize(
        self, model: RecognitionModel, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt
    ) -> RecognitionOutcome:
        """
        Answer like the fake session once the gate is open.

        Parameters
        ----------
        model : RecognitionModel
            Settings deciding the task and the error.
        pictures : Sequence[KeyedPicture]
            Pictures with their keys.
        prompt : LabeledPrompt
            Classes to find.

        Returns
        -------
        RecognitionOutcome
            One result per picture.
        """
        error: Exception | None = self.errors.get(model.preset.label)
        self.started.set()
        assert self.gate.wait(10.0)
        self.batch_sizes.append(len(pictures))
        if error is not None:
            raise error
        if self.memory_limit is not None and len(pictures) > self.memory_limit:
            raise DeviceMemoryError(f"MPS backend out of memory recognizing {len(pictures)} pictures")
        return super().recognize(model, pictures, prompt)
