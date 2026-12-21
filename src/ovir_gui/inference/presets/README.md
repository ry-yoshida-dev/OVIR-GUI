# presets

## Overview

The YAML presets shipped with the model libraries: `PresetCatalog` discovers them, `PresetReference` names one, `BackendTraits` holds the options of a model family, and `ModelSelection` holds a chosen preset with the overrides of every kind of model in the flat form saved in the session and exchanged with the model settings panel; `models/` reads it into a typed `ModelSetup`. `SegmentationMode` enumerates the segmentation interfaces, each read from its own preset folder. Presets loading the same weights are offered as one model of a family, and `SegmentationUsage` decides which of them runs.

## Components

| Component | Description |
| --- | --- |
| [backend_traits.py](./backend_traits.py) | `BackendTraits` holds the options a model family offers: image poolings and detector boxes. |
| [catalog.py](./catalog.py) | `PresetCatalog` discovers model presets of every task from `<root>/<backend>/<name>.yaml`, and from `<root>/<folder>/<family>/<name>.yaml` for nested folders. |
| [model.py](./model.py) | `ModelPreset` describes the YAML preset of one model shipped with a model library. |
| [override_limits.py](./override_limits.py) | `OverrideLimits` checks the values a preset override may take, alike in the flat selection and the typed overrides of each kind of model. |
| [reference.py](./reference.py) | `PresetReference` names one preset of the catalog by task, model family and preset name. |
| [segmentation_mode.py](./segmentation_mode.py) | `SegmentationMode` enumerates the segmentation interfaces, each read from its own preset folder. |
| [segmentation_target.py](./segmentation_target.py) | `SegmentationTarget` enumerates what a segmentation model segments: all matches, one object per phrase or everything. |
| [segmentation_usage.py](./segmentation_usage.py) | `SegmentationUsage` pairs a target with tracking and names the backends running it for a model family. |
| [selection.py](./selection.py) | `ModelSelection` holds the preset chosen in the model settings with the overrides of every kind of model in flat fields, as saved and sent. |
