# execution

## Overview

Running a loaded recognizer over mini-batches of pictures: `RecognizerSession` keeps one model loaded, shrinking pictures larger than the chosen limit with `PictureShrinker`, and `RecognitionOutcome` holds the results of each mini-batch.

## Components

| Component | Description |
| --- | --- |
| [outcome.py](./outcome.py) | `RecognitionOutcome` holds the results of one mini-batch with what it cost. |
| [picture_shrinker.py](./picture_shrinker.py) | `PictureShrinker` shrinks pictures whose long side exceeds the chosen limit, with the drawings on them, and maps the boxes and masks found back to the full pictures. |
| [session.py](./session.py) | `RecognizerSession` keeps one loaded model and reloads only when other weights are needed; a GPU out of memory is released and raised as `DeviceMemoryError`. |
