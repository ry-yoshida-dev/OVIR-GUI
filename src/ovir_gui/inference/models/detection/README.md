# detection

## Overview

Object detection with `open_vocabulary_detector`: `DetectionModel` holds the settings of a detector and `DetectionRecognizer` runs it.

## Components

| Component | Description |
| --- | --- |
| [model_overrides.py](./model_overrides.py) | `DetectionOverrides` holds the values of a preset changed in the model settings: NMS threshold and batch size. |
| [recognition_model.py](./recognition_model.py) | `DetectionModel` holds the settings of an `open_vocabulary_detector` object detector. |
| [recognizer.py](./recognizer.py) | `DetectionRecognizer` wraps a loaded `open_vocabulary_detector` detector. |
