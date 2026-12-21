# promptable_segmentation

## Overview

Segmentation of the objects marked by points and boxes on each picture: `PromptableSegmentationModel` holds the settings and `PromptableSegmentationRecognizer` runs it. A promptable preset with a concept preset of the same family and name is not offered on its own; `SegmentationModel` runs it for the marks.

## Components

| Component | Description |
| --- | --- |
| [model_overrides.py](./model_overrides.py) | `PromptableSegmentationOverrides` holds the values of a preset changed in the model settings: batch size. |
| [recognition_model.py](./recognition_model.py) | `PromptableSegmentationModel` holds the settings of a promptable segmenter (SAM, SAM 2, SAM 3 tracker, EdgeTAM, Florence-2). |
| [recognizer.py](./recognizer.py) | `PromptableSegmentationRecognizer` segments the objects marked on each picture, reusing the encodings of recent pictures. |
