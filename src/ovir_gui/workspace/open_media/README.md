# open_media

## Overview

Image and video files the user has open beyond what `WorkingState` holds for the current task: `MediaList` opens and closes the files of the current task, `TaskMedia` keeps the open media of a task that is not shown, `OpenedMedia` holds files read off the owning thread before they are added, and `ClosedUploads` deletes the uploads no task has open.

## Components

| Component | Description |
| --- | --- |
| [addition.py](./addition.py) | `OpenedMedia` holds the image and video files found and read off the owning thread, before they are added to the open media. |
| [closed_uploads.py](./closed_uploads.py) | `ClosedUploads` finds the uploaded files no task has open and deletes them with their results and playable copies, forgetting undo steps that would open them again. |
| [media_change.py](./media_change.py) | `MediaChange` is one opening or closing of files with their positions in the list and the picture shown before and after, for undo and redo. |
| [media_list.py](./media_list.py) | `MediaList` opens files off the owning thread, closes them, undoes and redoes that, opens the media of the last session again, and tells which files its undo steps open or close. |
| [upload_selection.py](./upload_selection.py) | `UploadSelection` holds the uploaded files picked for deletion and the room they take. |
| [task.py](./task.py) | `TaskMedia` holds the open media and shown picture of a task that is not shown. |
