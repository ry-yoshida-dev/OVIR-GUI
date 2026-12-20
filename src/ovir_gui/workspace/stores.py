from dataclasses import dataclass
from pathlib import Path

from ..storage import (
    ClassListStore,
    ClassSetStore,
    ClassThresholdStore,
    DuplicateSuppressionStore,
    LabelModeStore,
    LicenseConsentStore,
    ModelUnloadingStore,
    PicturePromptStore,
    PlaybackStore,
    ResultsStore,
    SessionStore,
    TextTemplateStore,
    UploadStore,
)


@dataclass(frozen=True)
class WorkspaceStores:
    """
    Data directory the workspace reads at start and writes after changes, ``ovir_gui_data`` by default.

    ```text
    ovir_gui_data/
    ├── last_classes_<task>.ovirset  # classes of each task in the last run with their reference images
    ├── classes/<name>.ovirset  # saved class sets with their reference images
    ├── results/                # results of every model profile: profiles.json and one file per image or run of frames
    ├── class_thresholds.json   # minimum confidence per task, class and phrase
    ├── duplicate_suppression.json  # review suppression of overlapping boxes per task
    ├── label_mode.json         # label mode chosen for classifications
    ├── license_consent.json    # licenses of optional modules the user accepted
    ├── model_unloading.json    # minutes without inference before the model is unloaded
    ├── picture_prompts.json    # exemplar boxes and object marks drawn on pictures per task
    ├── session.json            # open media, shown picture, task, sampling, model choices
    ├── text_templates.json     # text templates saved for reuse by classifiers
    ├── uploads/                # files uploaded from a browser
    └── playback/               # browser-playable copies of videos the browser cannot decode
    ```

    Attributes
    ----------
    root_directory : Path
        Data directory.
    class_list_store : ClassListStore
        Classes of each task in the last run with their reference images.
    class_set_store : ClassSetStore
        Saved class sets with their reference images.
    results_store : ResultsStore
        Results of every model.
    class_threshold_store : ClassThresholdStore
        Minimum confidence of each class per task.
    duplicate_suppression_store : DuplicateSuppressionStore
        Review suppression of overlapping boxes per task.
    label_mode_store : LabelModeStore
        Label mode chosen for classifications.
    license_consent_store : LicenseConsentStore
        Licenses of optional modules the user accepted.
    model_unloading_store : ModelUnloadingStore
        Minutes without inference before the model is unloaded.
    picture_prompt_store : PicturePromptStore
        Exemplar boxes and object marks drawn on pictures per task.
    session_store : SessionStore
        What was open and chosen.
    text_template_store : TextTemplateStore
        Text templates saved for reuse by classifiers.
    upload_store : UploadStore
        Files sent from a browser.
    playback_store : PlaybackStore
        Browser-playable copies of videos.
    """

    root_directory: Path
    class_list_store: ClassListStore
    class_set_store: ClassSetStore
    results_store: ResultsStore
    class_threshold_store: ClassThresholdStore
    duplicate_suppression_store: DuplicateSuppressionStore
    label_mode_store: LabelModeStore
    license_consent_store: LicenseConsentStore
    model_unloading_store: ModelUnloadingStore
    picture_prompt_store: PicturePromptStore
    session_store: SessionStore
    text_template_store: TextTemplateStore
    upload_store: UploadStore
    playback_store: PlaybackStore

    @classmethod
    def in_directory(cls, root_directory: Path) -> "WorkspaceStores":
        """
        Create the stores of one data directory.

        Parameters
        ----------
        root_directory : Path
            Data directory; created only when something is written.

        Returns
        -------
        WorkspaceStores
            Every store of the directory.
        """
        return cls(
            root_directory=root_directory,
            class_list_store=ClassListStore(root_directory),
            class_set_store=ClassSetStore(root_directory),
            results_store=ResultsStore(root_directory),
            class_threshold_store=ClassThresholdStore(root_directory),
            duplicate_suppression_store=DuplicateSuppressionStore(root_directory),
            label_mode_store=LabelModeStore(root_directory),
            license_consent_store=LicenseConsentStore(root_directory),
            model_unloading_store=ModelUnloadingStore(root_directory),
            picture_prompt_store=PicturePromptStore(root_directory),
            session_store=SessionStore(root_directory),
            text_template_store=TextTemplateStore(root_directory),
            upload_store=UploadStore(root_directory),
            playback_store=PlaybackStore(root_directory),
        )
