# model_settings

## Overview

What the settings of every kind of model in `models/` share: the preset chosen with its device, precision and overrides, the part every model library reads alike, and which threshold settings a model shows.

## Components

| Component | Description |
| --- | --- |
| [engine.py](./engine.py) | `EngineSettings` is the part of the settings every model library shares: the checkpoint and how it runs. |
| [mark_model_resolver.py](./mark_model_resolver.py) | `MarkModelResolver` finds the model of a family that reads object marks for a model reading class queries, and runs it on the same device and precision. |
| [setup.py](./setup.py) | `ModelSetup` is the chosen preset with its device, precision and the `ModelOverrides` of its kind of model. |
| [threshold_controls.py](./threshold_controls.py) | `ThresholdControls` tells which threshold settings a model reads, shown with its settings. |
