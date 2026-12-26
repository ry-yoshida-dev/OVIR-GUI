from dataclasses import replace

from ..inference import LicensedDependency
from ..results import LabelMode, RecognitionTask
from ..storage import ClassSet, Session
from ..workspace import WorkspaceStores


class SettingsTransfer:
    """
    Copies the settings the GUI saved in its data directory into the data directory of a batch run.

    Copied are the task, the model choices with their options, the frame step, the classes of every task with their
    reference images, the drawings, the class minimums, the duplicate suppression, the label mode, the accepted
    licenses and the text templates. The open media of the session and the stored results are left behind, so the run
    recognizes only the files it is given, and the GUI's data directory is only read.
    """

    def __init__(self, source: WorkspaceStores, target: WorkspaceStores) -> None:
        """
        Pair the data directory read with the one written.

        Parameters
        ----------
        source : WorkspaceStores
            Data directory of the GUI.
        target : WorkspaceStores
            Data directory of the batch run.
        """
        self._source: WorkspaceStores = source
        self._target: WorkspaceStores = target

    def copy(self) -> dict[RecognitionTask, str]:
        """
        Copy the settings; parts the GUI never saved, or saved unreadably, keep their defaults.

        Returns
        -------
        dict[RecognitionTask, str]
            Tasks whose saved classes could not be read with the error, as recognizing the default classes instead
            would go unnoticed.

        Raises
        ------
        OSError
            If the data directory of the batch run cannot be written.
        """
        session: Session = self._source.session_store.load()
        self._target.session_store.save(replace(session, media={}))
        unread_classes: dict[RecognitionTask, str] = {}
        for task in RecognitionTask:
            class_set: ClassSet | None
            try:
                class_set = self._source.class_list_store.load(task)
            except (OSError, ValueError) as error:
                unread_classes[task] = str(error)
                continue
            if class_set is not None:
                self._target.class_list_store.save(task, class_set)
        self._target.picture_prompt_store.save(self._source.picture_prompt_store.load())
        self._target.class_threshold_store.save(self._source.class_threshold_store.load())
        self._target.duplicate_suppression_store.save(self._source.duplicate_suppression_store.load())
        label_mode: LabelMode | None = self._source.label_mode_store.load()
        if label_mode is not None:
            self._target.label_mode_store.save(label_mode)
        accepted: frozenset[LicensedDependency] = self._source.license_consent_store.load()
        if accepted:
            self._target.license_consent_store.save(accepted)
        templates: tuple[str, ...] | None = self._source.text_template_store.load()
        if templates is not None:
            self._target.text_template_store.save(templates)
        return unread_classes
