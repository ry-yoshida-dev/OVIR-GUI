# models

## Overview

The models a preset builds: settings of one model and the loaded recognizer turning pictures and a prompt into the `FrameResult`s of `results/`, with one directory per kind of model.

## Components

| Component | Description |
| --- | --- |
| [classification/](./classification/README.md) | Classifier settings, recognizer, prompt and query layout, and scoring of text-vector logits. |
| [concept_tracking/](./concept_tracking/README.md) | Video concept tracker settings and recognizer. |
| [detection/](./detection/README.md) | Detector settings, recognizer and the detector prompt shared with the segmenters. |
| [mask_generation/](./mask_generation/README.md) | Automatic mask generator settings and recognizer. |
| [object_tracking/](./object_tracking/README.md) | Video object tracker settings and recognizer. |
| [promptable_segmentation/](./promptable_segmentation/README.md) | Promptable segmenter settings, recognizer and the object prompt shared with the object trackers. |
| [segmentation/](./segmentation/README.md) | Instance segmenter settings and recognizer. |
| [engine_settings.py](./engine_settings.py) | `EngineSettings` is the part of the settings every model library shares: checkpoint, device and precision. |
| [marked_objects.py](./marked_objects.py) | `MarkedObjects` reports the objects marked on the pictures together with the instances of the class queries, loading the model reading the marks when needed. |
| [mask_instances.py](./mask_instances.py) | `MaskInstances` collects the masks found on one picture into its `FrameResult`. |
| [model_overrides.py](./model_overrides.py) | `ModelOverrides` is the values of a preset the user changed, typed by each kind of model in its own directory and converted from and to the flat `ModelSelection`. |
| [recognition_model.py](./recognition_model.py) | `RecognitionModel` is the task-independent view of the settings of one model, read from its preset section the same way for every model, and applying a `ModelSetup` of its own kind of overrides. |
| [recognizer.py](./recognizer.py) | `Recognizer` is a loaded model turning keyed pictures and a prompt into library-independent `FrameResult`s. |
| [registry.py](./registry.py) | `ModelRegistry` looks up the model class of a task and segmentation mode, reading presets and backend options through it; a new kind of model is added there. |
| [setup.py](./setup.py) | `ModelSetup` is the chosen preset with its device, precision and the `ModelOverrides` of its kind of model. |
| [threshold_controls.py](./threshold_controls.py) | `ThresholdControls` tells which threshold settings a model reads, shown with its settings. |
