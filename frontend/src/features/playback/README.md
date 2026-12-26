# playback

## Overview

Video playback with findings.

## Components

| Component | Responsibility |
|---|---|
| [ActiveEvents.tsx](ActiveEvents.tsx) | Reports the events going on at the frame in view. |
| [CountChart.tsx](CountChart.tsx) | Chart of finding counts along a video. |
| [FrameFindings.tsx](FrameFindings.tsx) | Findings kept on the frame in view, counted per class. |
| [GapBridgingPicture.tsx](GapBridgingPicture.tsx) | Example frames of a video over the events they make when short gaps are bridged. |
| [LivePlaybackGate.tsx](LivePlaybackGate.tsx) | Holds playback just behind a live run. |
| [Playback.css](Playback.css) | Styles of video playback, the timeline and the video findings panel. |
| [PlaybackCursor.tsx](PlaybackCursor.tsx) | Line over the count chart at the frame in view. |
| [TimelineMark.tsx](TimelineMark.tsx) | One span of frames on the timeline. |
| [TimelineMarks.tsx](TimelineMarks.tsx) | Inferred frames and class rows of the timeline. |
| [usePlayedFrame.ts](usePlayedFrame.ts) | Frame in view, for the components that draw every played frame. |
| [VideoControls.tsx](VideoControls.tsx) | Playback controls, and whether the video is being converted for the browser or why that failed. |
| [VideoEventRow.tsx](VideoEventRow.tsx) | One event of a video in the event table. |
| [VideoEventTable.tsx](VideoEventTable.tsx) | Events of a video, following playback. |
| [VideoFindingsOverlay.tsx](VideoFindingsOverlay.tsx) | Findings drawn over the playing video, clickable, reporting the frame in view. |
| [VideoFindingsPanel.tsx](VideoFindingsPanel.tsx) | Video findings of the results pane. |
| [VideoResultPlayer.tsx](VideoResultPlayer.tsx) | Video player drawing findings on each frame. |
| [VideoTimeline.tsx](VideoTimeline.tsx) | Seekable timeline. |
| [usePlaybackSync.ts](usePlaybackSync.ts) | Keeps playback, frame results and the shown frame in sync. |
| [useFrameTimes.ts](useFrameTimes.ts) | Times of the frames of a video, loaded when its frame rate varies. |
| [useVideoPlayerFallback.ts](useVideoPlayerFallback.ts) | Falls back to server-decoded frames when the browser player fails. |
