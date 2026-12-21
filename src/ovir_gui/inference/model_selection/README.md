# model_selection

## Overview

Choosing the model to run: `ModelRegistry` tells which model class reads a preset, `ModelSelector` lists the presets of every task and builds the chosen one, and `LicenseConsent` refuses a model needing a licensed module until the user accepts its license.

## Components

| Component | Description |
| --- | --- |
| [license_consent.py](./license_consent.py) | `LicenseConsent` records the licensed modules the user accepted in this session and refuses models needing others. |
| [registry.py](./registry.py) | `ModelRegistry` looks up the model class of a task and segmentation mode, reading presets and backend options through it; a new kind of model is added there. |
| [selector.py](./selector.py) | `ModelSelector` lists the presets of every task, reads a saved or sent `ModelSelection` into a `ModelSetup` and builds the model of a chosen preset with its overrides applied. |
