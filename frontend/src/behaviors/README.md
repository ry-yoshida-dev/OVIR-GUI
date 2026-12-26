# behaviors

## Overview

Reusable logic built on React hooks, with no knowledge of a specific feature.

## Components

| Component | Responsibility |
|---|---|
| [download.ts](download.ts) | Saves data as a file through the browser. |
| [errorReports.ts](errorReports.ts) | Records where each action started and holds the error to show beside it, passing errors with no place on screen on. |
| [pressKeys.ts](pressKeys.ts) | Lets Enter and Space press a clickable element that is not a button. |
| [tabIconMark.ts](tabIconMark.ts) | Shows or hides a dot on the tab icon telling that something finished while the tab was away. |
| [textConversion.ts](textConversion.ts) | Tells whether an input method takes a key, e.g. Enter confirming a Japanese conversion. |
| [typingTarget.ts](typingTarget.ts) | Tells whether keys are being typed into a field. |
| [undoKeys.ts](undoKeys.ts) | Tells whether a shortcut undoes or redoes. |
| [useActionRunner.ts](useActionRunner.ts) | Runs server requests, showing their errors beside the control that started them, and runs again what the server held back once the caller's approval agrees. |
| [useAsyncResource.ts](useAsyncResource.ts) | Loads a value asynchronously per key, keeping the answer of the latest request that has settled; also an accumulating variant. |
| [useDismiss.ts](useDismiss.ts) | Closes a popup on outside clicks and Escape. |
| [useDraftValue.ts](useDraftValue.ts) | Shows an edited value at once and commits it after a pause or on request. |
| [useEscapeLayer.ts](useEscapeLayer.ts) | Lets Escape close only the popup, panel or dialog opened last. |
| [useEditableText.ts](useEditableText.ts) | Text typed into a field, starting over whenever the committed text changes. |
| [useFocusScope.ts](useFocusScope.ts) | Keeps the keyboard focus inside a dialog or menu and gives it back on closing. |
| [useKeyedInstance.ts](useKeyedInstance.ts) | Keeps one instance per key, creating a fresh one when the key changes. |
| [usePanelBeside.ts](usePanelBeside.ts) | Places a panel beside the pane holding the control that opened it, inside the window. |
| [usePointerDrag.ts](usePointerDrag.ts) | Drag with the main button, ending also when the system cancels the pointer. |
| [usePreloadedSource.ts](usePreloadedSource.ts) | Preloads an image source and returns it once it is ready. |
| [useRemainingTime.ts](useRemainingTime.ts) | Time a running count still takes, measured anew for every run or stage. |
| [useStableCallback.ts](useStableCallback.ts) | Callback whose identity never changes and that always runs the latest code. |
| [useStoredState.ts](useStoredState.ts) | React state persisted in browser storage; stored fields of another type fall back to the default. |
| [useViewportPosition.ts](useViewportPosition.ts) | Positions a popup next to its anchor inside the viewport. |
| [useVisibleRows.ts](useVisibleRows.ts) | Follows which rows of a long list are in view, to draw only those. |
