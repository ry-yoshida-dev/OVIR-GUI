# e2e

## Overview

Browser tests run by Playwright against the real server, started by [playwright.config.ts](../playwright.config.ts)
from [tests/end_to_end_server.py](../../tests/end_to_end_server.py) with the fake recognizer and two generated images.

## Components

| Component | Responsibility |
|---|---|
| [classEditing.spec.ts](classEditing.spec.ts) | Classes added one after another land in place, and the undo shortcut brings back a removed class. |
| [endToEndServer.ts](endToEndServer.ts) | Port and access token of the server the tests start. |
| [fileBrowser.spec.ts](fileBrowser.spec.ts) | The server file dialog opens the folder typed, ignores the second click of a double click on a folder, and draws only the files in view. |
| [smoke.spec.ts](smoke.spec.ts) | Opens media, adds a class, infers, rejects a finding and exports through the interface. |
| [textEntry.spec.ts](textEntry.spec.ts) | Keys converting a text do not end its entry, and Enter opening or closing a dialog presses no button besides. |
