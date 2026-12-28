# scheduling

## Overview

The thread owning the workspace state: `TaskScheduler` abstracts it, `ScheduledCall` is a callback scheduled on it, and `DeferredSaver` writes changed state shortly after a change, off that thread.

## Components

| Component | Description |
| --- | --- |
| [deferred_saver.py](./deferred_saver.py) | `DeferredSaver` writes one piece of workspace state shortly after it changes, at the latest 30 seconds after the first unsaved change, off the owning thread, tries a failed write again, and never overlaps or replaces a newer write. |
| [scheduled_call.py](./scheduled_call.py) | `ScheduledCall` is a callback scheduled to run later that can still be cancelled. |
| [task_scheduler.py](./task_scheduler.py) | `TaskScheduler` abstracts the thread owning the workspace state, like the GUI thread of a desktop application. |
