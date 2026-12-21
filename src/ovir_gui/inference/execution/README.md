# execution

## Overview

Running a loaded recognizer over mini-batches of pictures: `RecognizerSession` keeps one model loaded and `RecognitionOutcome` holds the results of each mini-batch.

## Components

| Component | Description |
| --- | --- |
| [outcome.py](./outcome.py) | `RecognitionOutcome` holds the results of one mini-batch with what it cost. |
| [session.py](./session.py) | `RecognizerSession` keeps one loaded model and reloads only when other weights are needed; a GPU out of memory is released and raised as `DeviceMemoryError`. |
