# inference

## Overview

Bridge between the GUI and the model libraries `open_vocabulary_classification`, `open_vocabulary_detector` and `open_vocabulary_segmentation`: discovering presets, building and loading the chosen model, and converting its output into the library-independent results of `results/`.

## Components

| Component | Description |
| --- | --- |
| [benchmarks/](./benchmarks/README.md) | LVIS AP and GFLOPs of the detection checkpoints, read from `catalog.json`. |
| [compute/](./compute/README.md) | Compute device, precision, the GPU backends available on this machine and the error of a GPU out of memory. |
| [execution/](./execution/README.md) | The session keeping one model loaded, the outcome of each mini-batch and the position of a tracker's stream. |
| [licensing/](./licensing/README.md) | Licensed optional modules and their terms. |
| [model_hub/](./model_hub/README.md) | The Hugging Face account weights are downloaded with, access to repositories shared on request, and logging in. |
| [model_selection/](./model_selection/README.md) | The selector building the chosen preset with its overrides, and the consent licensed models need. |
| [models/](./models/README.md) | `RecognitionModel` and `Recognizer` with one directory per kind of model: classification, detection and the five segmentation interfaces. |
| [presets/](./presets/README.md) | Preset discovery, and the chosen preset with its overrides. |
| [profiles/](./profiles/README.md) | Identity of the model and options a result was recognized with. |
| [weights/](./weights/README.md) | Finding, sizing and deleting downloaded weights. |
