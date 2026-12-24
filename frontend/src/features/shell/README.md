# shell

## Overview

App frame: task tabs with the messages beside them, the three panes, notices and app dialogs.

## Components

| Component | Responsibility |
|---|---|
| [AppDialogs.tsx](AppDialogs.tsx) | Dialogs opened from the app frame. |
| [AppErrorBoundary.tsx](AppErrorBoundary.tsx) | Shows an error screen when rendering fails. |
| [AppMessageBand.tsx](AppMessageBand.tsx) | Messages beside the task tabs: what just happened, the running upload, and a problem until dismissed. |
| [BinderShape.tsx](BinderShape.tsx) | Binder-shaped background of the task tabs. |
| [BinderTabs.tsx](BinderTabs.tsx) | Task tabs; while a job runs, the other tabs are disabled and say why. |
| [CanvasPane.tsx](CanvasPane.tsx) | Center pane. |
| [CenterModeToggle.tsx](CenterModeToggle.tsx) | Toggle between the gallery and the image view. |
| [ConnectionIndicator.tsx](ConnectionIndicator.tsx) | Server connection state. |
| [DropOverlay.tsx](DropOverlay.tsx) | Overlay shown while files are dragged over the app. |
| [Notices.tsx](Notices.tsx) | Notices from the server. |
| [PaneHeader.tsx](PaneHeader.tsx) | Header of a pane. |
| [ResultsPane.tsx](ResultsPane.tsx) | Right pane with results. |
| [SetupPane.tsx](SetupPane.tsx) | Left pane with media, classes, model and run settings. |
| [Shell.css](Shell.css) | Styles of the app frame: task tabs, messages, panes, notices and drop overlay. |
| [ShortcutGroupView.tsx](ShortcutGroupView.tsx) | Shortcuts of one place in the app, in the shortcut list. |
| [ShortcutsDialog.tsx](ShortcutsDialog.tsx) | List of every keyboard shortcut, opened from the top right or with ?. |
| [TaskGlyph.tsx](TaskGlyph.tsx) | Icon of a recognition task. |
| [useGlobalShortcuts.ts](useGlobalShortcuts.ts) | App-wide keyboard shortcuts, ? for the shortcut list included. |
