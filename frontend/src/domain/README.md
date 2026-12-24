# domain

## Overview

Pure TypeScript logic without React: computations, formatting and data models used by the UI.

## Components

| Component | Responsibility |
|---|---|
| [activeObject.ts](activeObject.ts) | The object that the next click on a picture changes, and when it is let go. |
| [aggregationDiagram.ts](aggregationDiagram.ts) | Layout of the diagram showing how classification scores are aggregated. |
| [aggregationRows.ts](aggregationRows.ts) | Conversion between aggregation steps and the two-row editor model. |
| [annotatedSnapshot.ts](annotatedSnapshot.ts) | Renders the shown picture with its annotations to an image for copying. |
| [binderGeometry.ts](binderGeometry.ts) | Sizes, positions and outlines of the binder of task tabs. |
| [busyReason.ts](busyReason.ts) | Why the controls waiting for a running inference or export are disabled. |
| [classMinimum.ts](classMinimum.ts) | Minimum confidence of a class. |
| [classPairs.ts](classPairs.ts) | Ranks class pairs from a class matrix. |
| [classSetNames.ts](classSetNames.ts) | Whether two class set names name the same saved set. |
| [classUse.ts](classUse.ts) | Says which class prompts the chosen model leaves out. |
| [columnFacets.ts](columnFacets.ts) | Value and range facets of result table columns, used by filters. |
| [columnWidths.ts](columnWidths.ts) | Fits result table column widths to their content. |
| [confidenceOverview.ts](confidenceOverview.ts) | Score distributions per class and prompt for the review panel. |
| [countPaths.ts](countPaths.ts) | Lines of the count chart along a video. |
| [countTicks.ts](countTicks.ts) | Round axis values for counts. |
| [connectionLostError.ts](connectionLostError.ts) | Error of a request the server never answered, which may work once it is reachable again. |
| [deepEquality.ts](deepEquality.ts) | Compares two pieces of JSON data by content. |
| [displayOptions.ts](displayOptions.ts) | Display options for findings (labels, scores, findings below the minimum score). |
| [draftCommitter.ts](draftCommitter.ts) | Holds an edited value until it is sent, so that fast edits build on each other. |
| [droppedFiles.ts](droppedFiles.ts) | Picks the dropped or chosen files with the suffixes the server sends and names the ones that cannot be read. |
| [errorMessage.ts](errorMessage.ts) | Message of a caught error, whatever was thrown. |
| [editQueue.ts](editQueue.ts) | Runs edits one after another. |
| [embedBridge.ts](embedBridge.ts) | Message protocol between an embedding page and the app. |
| [findingInterpolator.ts](findingInterpolator.ts) | Moves video findings between sampled frames so they follow moving objects. |
| [findingPainter.ts](findingPainter.ts) | Draws findings of a video frame on a canvas. |
| [followingValue.ts](followingValue.ts) | Holds back the loaded results until the loaded state is at least as new. |
| [frameResultIndex.ts](frameResultIndex.ts) | Index of video frame results by frame number. |
| [frameTimes.ts](frameTimes.ts) | When each frame of a video is shown, evenly spaced or not. |
| [frameView.ts](frameView.ts) | View model of a frame's findings and class colors. |
| [galleryGroups.ts](galleryGroups.ts) | Grouping and sorting of classification gallery pictures. |
| [galleryLayout.ts](galleryLayout.ts) | Columns and row heights of a gallery. |
| [galleryNavigation.ts](galleryNavigation.ts) | Keyboard navigation over tiled gallery groups. |
| [galleryTiles.ts](galleryTiles.ts) | Rows, tile lookup, average confidence, class list and tooltip shared by both galleries. |
| [guards.ts](guards.ts) | Building blocks that check the type of data from outside the app and name the place that is wrong. |
| [inferenceProgress.ts](inferenceProgress.ts) | What the progress of the running inference says. |
| [livePace.ts](livePace.ts) | Estimates recognition speed and the playback rate that stays just behind it. |
| [maskOutlineCache.ts](maskOutlineCache.ts) | Cache of mask outlines decoded from the server. |
| [mediaGroups.ts](mediaGroups.ts) | Grouping and ordering of media in the media list. |
| [mediaSelection.ts](mediaSelection.ts) | Media a run applies to, from the checked and current media. |
| [modelSettings.ts](modelSettings.ts) | Model panel with the settings that were chosen but not confirmed by the server yet. |
| [numbers.ts](numbers.ts) | Clamping and byte size formatting. |
| [overlapOverview.ts](overlapOverview.ts) | Overlap statistics between findings for the review panel. |
| [panelPlacement.ts](panelPlacement.ts) | Where a panel beside a pane opens and how much room it has there. |
| [pictureGallery.ts](pictureGallery.ts) | Tiles and sorting of the picture gallery. |
| [playbackPosition.ts](playbackPosition.ts) | Playback position of a video in frames and seconds. |
| [playbackRequests.ts](playbackRequests.ts) | Frames, live runs and followed playback asked for in the browser until the server settles them. |
| [pictureFindingPainter.ts](pictureFindingPainter.ts) | Draws findings of a still picture on a canvas and finds the one under the pointer. |
| [polygonPath.ts](polygonPath.ts) | SVG path of polygons. |
| [progressPace.ts](progressPace.ts) | Estimates the time a run still takes from how fast it went lately. |
| [promptInputs.ts](promptInputs.ts) | Prompt inputs a model accepts. |
| [rateLimitedLoader.ts](rateLimitedLoader.ts) | Loads again when something changed, about once a second at most, and tries again after a failure. |
| [records.ts](records.ts) | Immutable record update helpers. |
| [resultColumns.ts](resultColumns.ts) | Result table column keys and kinds. |
| [resultTable.ts](resultTable.ts) | Result table rows, columns and scopes. |
| [resultsUpdate.ts](resultsUpdate.ts) | Puts the pictures that changed since the held result table into it. |
| [reviewFilter.ts](reviewFilter.ts) | Thresholds and filters applied when reviewing findings. |
| [reviewModes.ts](reviewModes.ts) | Review modes and histogram highlights. |
| [scoreBars.ts](scoreBars.ts) | Geometry of score bars in the result table. |
| [scoreHistogram.ts](scoreHistogram.ts) | Score histograms and value ranges. |
| [sets.ts](sets.ts) | Immutable set membership helpers. |
| [shortcutList.ts](shortcutList.ts) | Every keyboard shortcut of the app, grouped by where it acts, for the shortcut list. |
| [shortcutText.ts](shortcutText.ts) | Writes Command or Ctrl shortcuts the way the platform does, such as ⌘E on a Mac and Ctrl+E elsewhere. |
| [shownVideoResult.ts](shownVideoResult.ts) | Result drawn on a video frame, exact or interpolated. |
| [stateUpdate.ts](stateUpdate.ts) | Puts the open files whose entry changed since the held media list into it. |
| [statisticsFormat.ts](statisticsFormat.ts) | Number formatting for statistics. |
| [taskViews.ts](taskViews.ts) | Per-task view definitions (tabs, display toggles, columns). |
| [textTemplate.ts](textTemplate.ts) | Prompt template text and its words. |
| [timelineSpans.ts](timelineSpans.ts) | Joins neighbouring timeline marks. |
| [unusedPrompt.ts](unusedPrompt.ts) | Says why a kind of prompt is left out: a setting of the model, or the model itself. |
| [videoEvents.ts](videoEvents.ts) | Class appearance events along a video, and the events its gap rule makes of found and missed samples. |
| [videoTime.ts](videoTime.ts) | Video time formatting and timeline ticks. |
| [viewportPlacement.ts](viewportPlacement.ts) | Places popups and hints beside their anchor, inside the viewport. |
| [visibleRows.ts](visibleRows.ts) | Rows of a long list that are in view. |
