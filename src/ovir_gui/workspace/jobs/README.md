# jobs

## Overview

Recognition jobs: `InferenceCoordinator` starts foreground jobs at the user's request and background jobs chosen by `BackgroundPlanner`, `InferenceEngine` runs them on one worker thread, and `InferenceOutcomeHandler` stores what they report. `JobControl`, `RunProgress` and `JobSummary` describe a job while it runs and after it ends.

## Components

| Component | Description |
| --- | --- |
| [access_wait.py](./access_wait.py) | `WeightsAccessWait` holds back recognition whose model needs a Hugging Face login, keeping what the user asked for to start it again. |
| [background_planner.py](./background_planner.py) | `BackgroundPlanner` chooses what to recognize next in the background for the inference mode, frames ahead of a playing video first, and remembers what failed. |
| [control.py](./control.py) | `JobControl` is shared with the worker and tells whether a job should stop and how far it has come. |
| [engine.py](./engine.py) | `InferenceEngine` runs recognition jobs on one worker thread, foreground jobs first and background jobs in between, decoding the next pictures while a mini-batch is recognized and halving the mini-batches when the GPU runs out of memory, and leaving out single pictures the model fails on. |
| [failed_picture.py](./failed_picture.py) | `FailedPicture` is a picture left out because the model failed on it, with the reason. |
| [inference.py](./inference.py) | `InferenceJob` holds the pictures to recognize with one model and prompt. |
| [listener.py](./listener.py) | `InferenceListener` receives what the `InferenceEngine` reports, always on the owning thread. |
| [outcome_handler.py](./outcome_handler.py) | `InferenceOutcomeHandler` is the `InferenceListener` of the workspace: it stores recognized results, reports progress and job ends, and continues in the background. |
| [progress.py](./progress.py) | `RunProgress` is the progress of a running job, foreground or background. |
| [purpose.py](./purpose.py) | `JobPurpose` enumerates why a recognition job runs. |
| [coordinator.py](./coordinator.py) | `InferenceCoordinator` starts foreground jobs at the user's request and background jobs whenever the engine is idle. |
| [summary.py](./summary.py) | `JobSummary` describes how a job ended. |
| [worker_signal.py](./worker_signal.py) | `WorkerSignal` enumerates the requests other than jobs sent to the worker of the `InferenceEngine`. |
