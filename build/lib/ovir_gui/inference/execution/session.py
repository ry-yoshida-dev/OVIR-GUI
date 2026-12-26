import gc
from collections.abc import Sequence
from contextlib import nullcontext
from time import perf_counter

from ...media import KeyedPicture
from ...prompting import LabeledPrompt
from ...results import FrameResult
from ..compute.device_availability import DeviceAvailability
from ..compute.device_memory_error import DeviceMemoryError
from ..model_hub.account import ModelHubAccount
from ..model_hub.offline_switch import HubOfflineSwitch
from ..models.recognition_model import RecognitionModel
from ..models.recognizer import Recognizer
from .outcome import RecognitionOutcome
from .picture_shrinking import PictureShrinking


class RecognizerSession:
    """
    Keeps one loaded model and switches it only when the requested model needs other weights.

    Settings differing only in what is read at inference time, such as thresholds or batch size, reuse the loaded
    model. Switching releases the previous model before loading the next, so two models never share the device. With a
    Hugging Face account, a model is loaded only once the account may download all of its weights or they are completely
    on this computer.
    """

    def __init__(self, model_hub_account: ModelHubAccount | None = None) -> None:
        """
        Start without a loaded model.

        Parameters
        ----------
        model_hub_account : ModelHubAccount | None, optional
            Account checked before a model loads; without one, loading reports what the hub refuses.
        """
        self._model_hub_account: ModelHubAccount | None = model_hub_account
        self._recognizer: Recognizer[RecognitionModel] | None = None
        self._is_newly_loaded: bool = False
        self._is_loaded_offline: bool = False

    @property
    def loaded_model(self) -> RecognitionModel | None:
        """
        Settings of the loaded model.

        Returns
        -------
        RecognitionModel | None
            ``None`` while no model is loaded.
        """
        return None if self._recognizer is None else self._recognizer.model

    def is_loaded_for(self, model: RecognitionModel) -> bool:
        """
        Whether a model can run without loading.

        Parameters
        ----------
        model : RecognitionModel
            Requested settings.

        Returns
        -------
        bool
            True when the loaded model has the same loading signature.
        """
        loaded_model: RecognitionModel | None = self.loaded_model
        return loaded_model is not None and loaded_model.loading_signature() == model.loading_signature()

    def load(self, model: RecognitionModel) -> None:
        """
        Load a model ahead of its first pictures; does nothing more than adopt the settings when it is loaded already.

        Parameters
        ----------
        model : RecognitionModel
            Settings to run with.

        Raises
        ------
        WeightsAccessError
            If downloading the model needs a Hugging Face login or the owner's approval; the loaded model is kept.
        """
        _ = self._prepare(model)

    def recognize(
        self, model: RecognitionModel, pictures: Sequence[KeyedPicture], prompt: LabeledPrompt
    ) -> RecognitionOutcome:
        """
        Recognize pictures, loading the requested model first if needed.

        Parameters
        ----------
        model : RecognitionModel
            Settings to run with.
        pictures : Sequence[KeyedPicture]
            RGB pictures with their keys; those whose long side exceeds the model's ``picture_long_side_limit`` are
            recognized shrunk, and their results mapped back to the full size.
        prompt : LabeledPrompt
            Classes with their queries and the drawings of the pictures.

        Returns
        -------
        RecognitionOutcome
            One result per image with the inference time, and whether these are the first pictures of a loaded model.

        Raises
        ------
        WeightsAccessError
            If downloading the model needs a Hugging Face login or the owner's approval; the loaded model is kept.
        DeviceMemoryError
            If the GPU ran out of memory; the model stays loaded and the memory the pictures took is released first, so
            fewer pictures can be tried right away.
        """
        recognizer: Recognizer[RecognitionModel] = self._prepare(model)
        is_model_reloaded: bool = self._is_newly_loaded
        self._is_newly_loaded = False
        started_at: float = perf_counter()
        results: tuple[FrameResult, ...] | None = None
        memory_error_message: str = ""
        limit: int | None = model.picture_long_side_limit
        shrinking: PictureShrinking | None = None if limit is None else PictureShrinking(limit)
        try:
            with HubOfflineSwitch.loading_later(self._is_loaded_offline):
                if shrinking is None:
                    results = tuple(recognizer.recognize(pictures, prompt))
                else:
                    results = shrinking.enlarged_results(
                        recognizer.recognize(
                            shrinking.shrunk_pictures(pictures), shrinking.shrunk_prompt(prompt, pictures)
                        ),
                        pictures,
                    )
        except RuntimeError as error:
            if not DeviceMemoryError.describes(error):
                raise
            memory_error_message = str(error)
        if results is None:
            # Released only after the except block, whose traceback keeps the tensors of the failed pass alive.
            self._release_device_memory()
            raise DeviceMemoryError(memory_error_message)
        return RecognitionOutcome(
            results=results,
            inference_seconds=perf_counter() - started_at,
            is_model_reloaded=is_model_reloaded,
        )

    def unload(self) -> None:
        """Release the loaded model and the GPU memory it held."""
        self._recognizer = None
        self._release_device_memory()

    @staticmethod
    def _release_device_memory() -> None:
        gc.collect()
        DeviceAvailability.release_cached_memory()

    def _prepare(self, model: RecognitionModel) -> Recognizer[RecognitionModel]:
        if self._recognizer is not None and self.is_loaded_for(model):
            self._recognizer.adopt(model)
            return self._recognizer
        is_cache_needed: bool = self._model_hub_account is not None and self._model_hub_account.require_access(
            model.downloaded_weights_paths
        )
        self.unload()
        with HubOfflineSwitch.offline() if is_cache_needed else nullcontext():
            self._recognizer = model.build_recognizer()
        self._is_loaded_offline = is_cache_needed
        self._is_newly_loaded = True
        return self._recognizer
