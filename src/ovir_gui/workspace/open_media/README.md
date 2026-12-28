# open_media

## Overview

Image and video files the user has open beyond what `WorkingState` holds for the current task: `MediaList` opens and closes the files of the current task, `TaskMedia` keeps the open media of a task that is not shown, `OpenedMedia` holds files read off the owning thread before they are added, `ClosedUploads` deletes the uploads no task has open, and `MissingFileResults` the results of files that no longer exist.

## Components

| Component | Description |
| --- | --- |
| [addition.py](./addition.py) | `OpenedMedia` holds the image and video files found and read off the owning thread, before they are added to the open media. |
| [closed_uploads.py](./closed_uploads.py) | `ClosedUploads` finds the uploaded files no task has open and deletes them with their results and playable copies, forgetting undo steps that would open them again. |
| [file_readings.py](./file_readings.py) | `FileReadings` holds the stamps of the open files as they are on disk, and the changed videos read again. |
| [file_watcher.py](./file_watcher.py) | `OpenFileWatcher` reads the open files again every few seconds, so results of replaced files are outdated and recognized again. |
| [media_change.py](./media_change.py) | `MediaChange` is one opening or closing of files with their positions in the list and the picture shown before and after, for undo and redo. |
| [media_list.py](./media_list.py) | `MediaList` opens files off the owning thread, closes them, undoes and redoes that, opens the media of the last session again, and tells which files its undo steps open or close. |
| [missing_file_results.py](./missing_file_results.py) | `MissingFileResults` finds the media files that no longer exist although results of them are saved, and deletes those results once the user confirmed them. |
| [missing_selection.py](./missing_selection.py) | `MissingFileSelection` holds the missing files found, the room their results take and the folders they were in. |
| [upload_selection.py](./upload_selection.py) | `UploadSelection` holds the uploaded files picked for deletion and the room they take. |
| [task.py](./task.py) | `TaskMedia` holds the open media and shown picture of a task that is not shown. |
