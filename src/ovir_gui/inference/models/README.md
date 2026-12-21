# models

## Overview

The models a preset builds: settings of one model and the loaded recognizer turning pictures and a prompt into the `FrameResult`s of `results/`, with one directory per kind of model.

## Components

| Component | Description |
| --- | --- |
| [classification/](./classification/README.md) | Classifier settings, recognizer, prompt and query layout, and scoring of text-vector logits. |
| [concept_tracking/](./concept_tracking/README.md) | Video concept tracker settings and recognizer. |
| [detection/](./detection/README.md) | Detector settings and recognizer. |
| [mask_generation/](./mask_generation/README.md) | Automatic mask generator settings and recognizer. |
| [object_tracking/](./object_tracking/README.md) | Video object tracker settings and recognizer. |
| [promptable_segmentation/](./promptable_segmentation/README.md) | Promptable segmenter settings and recognizer. |
| [segmentation/](./segmentation/README.md) | Instance segmenter settings and recognizer. |
| [model_overrides.py](./model_overrides.py) | `ModelOverrides` is the values of a preset the user changed, typed by each kind of model in its own directory and converted from and to the flat `ModelSelection`. |
| [recognition_model.py](./recognition_model.py) | `RecognitionModel` is the task-independent view of the settings of one model, read from its preset section the same way for every model, and applying a `ModelSetup` of its own kind of overrides. |
| [recognizer.py](./recognizer.py) | `Recognizer` is a loaded model turning keyed pictures and a prompt into library-independent `FrameResult`s. |
