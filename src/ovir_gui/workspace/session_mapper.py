from collections.abc import Iterable
from pathlib import Path

from ..inference import LicenseConsent, ModelSelector, ModelSetup
from ..media import FrameKey, VideoSampling
from ..results import RecognitionTask
from ..storage import Session, SessionMedia, SessionStore, SessionTaskSettings
from .messages.status_notifier import StatusNotifier
from .recognition.settings import RecognitionSettings
from .working_state import WorkingState


class SessionMapper:
    """
    Converts between the remembered ``Session`` and the state of the workspace, in both directions.

    Restoring keeps only what is still valid: model choices of presets that no longer exist, cannot run here or need a
    license the user has not accepted are dropped one by one, as are tasks without presets and non-positive frame
    steps. Sampling and inference choices are restored for each task. The remembered media of each task stay unopened
    until the task is shown, and are saved again unchanged until then. Saving writes the open media and shown picture
    of every task and the settings; a failed save is reported, not raised.
    """

    def __init__(
        self,
        model_selector: ModelSelector,
        license_consent: LicenseConsent,
        store: SessionStore,
        notifier: StatusNotifier,
        working: WorkingState,
        settings: RecognitionSettings,
    ) -> None:
        """
        Connect the mapper to the choices it restores and saves.

        Parameters
        ----------
        model_selector : ModelSelector
            Presets of every task, validating remembered model choices.
        license_consent : LicenseConsent
            Licenses accepted by the user, required by some models.
        store : SessionStore
            File remembering the session.
        notifier : StatusNotifier
            Views told about a failed save.
        working : WorkingState
            Open media and shown picture.
        settings : RecognitionSettings
            Choices of the user.
        """
        self._model_selector: ModelSelector = model_selector
        self._license_consent: LicenseConsent = license_consent
        self._store: SessionStore = store
        self._notifier: StatusNotifier = notifier
        self._working: WorkingState = working
        self._settings: RecognitionSettings = settings
        self._unopened_media: dict[RecognitionTask, SessionMedia] = {}

    def apply_stored(self) -> None:
        """Take over the valid choices of the remembered session into the settings."""
        session: Session = self._store.load()
        self._unopened_media = dict(session.media)
        for task, selection in session.selections.items():
            try:
                validated: ModelSetup = self._model_selector.validated(self._model_selector.setup_of(selection))
                self._license_consent.ensure_permitted(self._model_selector.model_of(validated))
            except (KeyError, ValueError, TypeError, PermissionError, ModuleNotFoundError):
                continue
            self._settings.setups[task] = validated
        if session.task is not None and session.task in self._model_selector.tasks:
            self._settings.task = session.task
        for task, task_settings in session.task_settings.items():
            if task_settings.frame_step is not None and task_settings.frame_step > 0:
                self._settings.samplings[task] = VideoSampling(task_settings.frame_step)
            if task_settings.inference_mode is not None:
                self._settings.inference_modes[task] = task_settings.inference_mode
            if task_settings.is_auto_inference is not None:
                self._settings.is_auto_inference_by_task[task] = task_settings.is_auto_inference

    def unopened_media(self, task: RecognitionTask) -> SessionMedia | None:
        """
        Remembered media of a task not opened yet in this run, kept until ``keep_unopened_media``.

        Parameters
        ----------
        task : RecognitionTask
            Task about to be shown.

        Returns
        -------
        SessionMedia | None
            Media of the last session; ``None`` when none were remembered or they were opened already.
        """
        return self._unopened_media.get(task)

    def keep_unopened_media(self, task: RecognitionTask, paths: Iterable[Path] = ()) -> None:
        """
        Stop remembering the media of the last session of a task, once they were opened again, except some of them.

        Parameters
        ----------
        task : RecognitionTask
            Task whose remembered media were opened.
        paths : Iterable[Path], optional
            Remembered files to go on remembering, such as those on a disconnected drive; none by default.
        """
        unopened: SessionMedia | None = self._unopened_media.pop(task, None)
        kept: tuple[Path, ...] = tuple(paths)
        if unopened is None or not kept:
            return
        is_shown_kept: bool = unopened.current_path in kept
        self._unopened_media[task] = SessionMedia(
            kept,
            unopened.current_path if is_shown_kept else None,
            unopened.current_frame_index if is_shown_kept else None,
        )

    def media_paths(self) -> frozenset[Path]:
        """
        Files any task has open, counting the remembered media of the tasks not shown yet.

        Returns
        -------
        frozenset[Path]
            Open files of every task.
        """
        return frozenset(path for media in self.session().media.values() for path in media.paths)

    def save(self) -> None:
        """Remember the open media and shown picture of every task and the settings, reporting a failed write."""
        self._notifier.save_reporting_failure(lambda: self._store.save(self.session()), "Could not save the session")

    def session(self) -> Session:
        """
        Session describing the current state.

        Returns
        -------
        Session
            Open media and shown picture of every task, and the settings.
        """
        media: dict[RecognitionTask, SessionMedia] = dict(self._unopened_media)
        for task, parked in self._working.parked_media.items():
            media[task] = self._remembered_with(task, tuple(parked.media), parked.current_key)
        media[self._settings.task] = self._remembered_with(
            self._settings.task, tuple(self._working.media), self._working.current_key
        )
        return Session(
            media=media,
            task=self._settings.task,
            task_settings={
                task: SessionTaskSettings(
                    frame_step=(
                        None if task not in self._settings.samplings else self._settings.samplings[task].frame_step
                    ),
                    inference_mode=self._settings.inference_modes.get(task),
                    is_auto_inference=self._settings.is_auto_inference_by_task.get(task),
                )
                for task in (
                    self._settings.samplings.keys()
                    | self._settings.inference_modes.keys()
                    | self._settings.is_auto_inference_by_task.keys()
                )
            },
            selections={task: setup.as_selection() for task, setup in self._settings.setups.items()},
        )

    def _remembered_with(
        self, task: RecognitionTask, paths: tuple[Path, ...], current_key: FrameKey | None
    ) -> SessionMedia:
        unopened: SessionMedia | None = self._unopened_media.get(task)
        if unopened is None:
            return self._media_of(paths, current_key)
        kept: tuple[Path, ...] = (*unopened.paths, *(path for path in paths if path not in unopened.paths))
        if current_key is None:
            return SessionMedia(kept, unopened.current_path, unopened.current_frame_index)
        return self._media_of(kept, current_key)

    @staticmethod
    def _media_of(paths: tuple[Path, ...], current_key: FrameKey | None) -> SessionMedia:
        return SessionMedia(
            paths=paths,
            current_path=None if current_key is None else current_key.path,
            current_frame_index=None if current_key is None else current_key.frame_index,
        )
