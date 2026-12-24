# payloads

## Overview

Builders of the JSON documents the routes of `web` answer with, one per part of the page.

## Components

| Component | Description |
| --- | --- |
| [class_view_builder.py](./class_view_builder.py) | `ClassViewBuilder` builds the classes with their reference images, their drawings picture by picture and counts of drawings, saved class sets, class minimums and duplicate suppression. |
| [frame_marks.py](./frame_marks.py) | `FrameMarks` is what the timeline shows at one recognized frame. |
| [frame_view.py](./frame_view.py) | `FrameView` is what is shown over one picture, detached from the workspace. |
| [frame_view_context.py](./frame_view_context.py) | `FrameViewContext` holds what the findings of the pictures of one request are read with. |
| [list_revision.py](./list_revision.py) | `ListRevision` counts the changes of a list sent to browsers and tells which revision a browser can follow from. |
| [listed_entry.py](./listed_entry.py) | `ListedEntry` is the entry of a picture in the result table with what it was built from. |
| [listed_picture.py](./listed_picture.py) | `ListedPicture` is a recognized picture of the result table. |
| [marked_object.py](./marked_object.py) | `MarkedObject` gathers the class and frames of one object marked on a media file. |
| [model_panel_builder.py](./model_panel_builder.py) | `ModelPanelBuilder` builds the model settings: model families, the usage of a segmentation model, presets with their inputs, weights and benchmarks, the drawings of the task and whether the chosen model reads each, the chosen model, devices, precisions and licenses. |
| [page_state_builder.py](./page_state_builder.py) | `PageStateBuilder` builds everything the page shows except result lists, with the whole media list or the files changed since a revision. |
| [reply_builder.py](./reply_builder.py) | `ReplyBuilder` builds the answers to actions and the plan of an export. |
| [result_view_builder.py](./result_view_builder.py) | `ResultViewBuilder` builds the findings of a picture or a video, the result table (whole, or the pictures changed since a revision) and the profile list. |
| [result_table_shape.py](./result_table_shape.py) | `ResultTableShape` is what the result table lists, whose change sends the whole table again. |
| [revised_entries.py](./revised_entries.py) | `RevisedEntries` numbers the entries of a list sent to browsers by the revision that changed them. |
| [shown_file.py](./shown_file.py) | `ShownFile` is the file of the shown picture as it is on disk now, or why it cannot be read. |
| [video_results_basis.py](./video_results_basis.py) | `VideoResultsBasis` is what all frames of a video depend on besides their results. |
| [video_revisions.py](./video_revisions.py) | `VideoRevisions` numbers the results of every open video, so browsers load only the frames that changed. |
| [statistics_view_builder.py](./statistics_view_builder.py) | `StatisticsViewBuilder` builds the class, picture and relation statistics and the comparison with another profile. |
| [timeline_builder.py](./timeline_builder.py) | `TimelineBuilder` builds the kept findings of every class over the recognized frames of a video. |
