# batch

## Overview

Batch run of `ovir-gui run`: `BatchRunner` drives a `Workspace` without the web server, recognizing the given images and videos and exporting the results. It works in a temporary data directory seeded with the settings the GUI saved, so the GUI's own data directory is only read. The output folder is tried before the model is loaded, and when an export fails the temporary data directory is kept, so the GUI can open and export the results.

## Components

| Component | Description |
| --- | --- |
| [calling_thread_scheduler.py](./calling_thread_scheduler.py) | `CallingThreadScheduler` is the `TaskScheduler` running the workspace on the thread waiting for it, with blocking work on a thread pool. |
| [delayed_call.py](./delayed_call.py) | `DelayedCall` is a callback of the scheduler waiting for its time, which can be cancelled. |
| [error.py](./error.py) | `BatchError` tells why a run could not recognize or export, worded for the terminal. |
| [output_folder_check.py](./output_folder_check.py) | `OutputFolderCheck` finds out whether files can be written to a folder, leaving nothing behind. |
| [progress_reporter.py](./progress_reporter.py) | `ProgressReporter` prints the status, activity and job progress of the workspace and keeps the errors it reports. |
| [runner.py](./runner.py) | `BatchRunner` applies the options over the saved settings, opens the media, recognizes every picture and exports them. |
| [settings_transfer.py](./settings_transfer.py) | `SettingsTransfer` copies the GUI's saved settings, without its open media and results, into the run's data directory. |
