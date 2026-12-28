from dataclasses import dataclass

from ...result_library import ResultLibrary
from ...results import RecognitionTask
from ...storage import ClassSet, ResultsSnapshot
from ..classes.picture_prompt_editor import PicturePromptEditor
from ..classes.workbench import ClassWorkbench
from ..exporting.coordinator import ExportCoordinator
from ..jobs.background_planner import BackgroundPlanner
from ..jobs.coordinator import InferenceCoordinator
from ..messages.status_notifier import StatusNotifier
from ..open_media.file_watcher import OpenFileWatcher
from ..open_media.media_list import MediaList
from ..playback.preparer import PlaybackPreparer
from ..recognition.model_choice import ModelChoice
from ..recognition.settings import RecognitionSettings
from ..recognition.text_templates import TextTemplateLibrary
from ..result_read_model import ResultReadModel
from ..review.profiles import ResultProfiles
from ..review.settings import ReviewSettings
from ..saved_results import SavedResults
from ..scheduling.deferred_saver import DeferredSaver
from ..session_mapper import SessionMapper
from ..working_state import WorkingState


@dataclass(frozen=True, eq=False)
class WorkspaceParts:
    """
    Connected parts of one workspace.

    Attributes
    ----------
    notifier : StatusNotifier
        Views following the workspace.
    working : WorkingState
        Open media, shown picture and shown profiles.
    settings : RecognitionSettings
        Task and the choices of each task.
    library : ResultLibrary
        Stored results.
    results_saver : DeferredSaver[ResultsSnapshot]
        Saver of the results.
    saved_results : SavedResults
        Saved results of the media files, read as the files are opened.
    class_savers : dict[RecognitionTask, DeferredSaver[ClassSet]]
        Saver of the classes of each task with their reference images.
    review : ReviewSettings
        Criteria findings must pass.
    text_templates : TextTemplateLibrary
        Saved text templates.
    workbench : ClassWorkbench
        Classes and drawings of every task.
    planner : BackgroundPlanner
        What the background recognizes next.
    models : ModelChoice
        Model chosen for each task.
    read_model : ResultReadModel
        What the results say about the open media.
    playback : PlaybackPreparer
        Browser-playable copies of videos.
    session : SessionMapper
        Remembered session.
    exports : ExportCoordinator
        Exports of the results.
    profiles : ResultProfiles
        Shown and compared profiles.
    jobs : InferenceCoordinator
        Recognition jobs.
    media_list : MediaList
        Opening and closing of media.
    file_watcher : OpenFileWatcher
        Notices open files replaced on disk.
    picture_prompts : PicturePromptEditor
        Editing of the drawings.
    """

    notifier: StatusNotifier
    working: WorkingState
    settings: RecognitionSettings
    library: ResultLibrary
    results_saver: DeferredSaver[ResultsSnapshot]
    saved_results: SavedResults
    class_savers: dict[RecognitionTask, DeferredSaver[ClassSet]]
    review: ReviewSettings
    text_templates: TextTemplateLibrary
    workbench: ClassWorkbench
    planner: BackgroundPlanner
    models: ModelChoice
    read_model: ResultReadModel
    playback: PlaybackPreparer
    session: SessionMapper
    exports: ExportCoordinator
    profiles: ResultProfiles
    jobs: InferenceCoordinator
    media_list: MediaList
    file_watcher: OpenFileWatcher
    picture_prompts: PicturePromptEditor
