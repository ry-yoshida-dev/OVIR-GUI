# model_selection

## Overview

Choosing the model to run: `ModelSelector` lists the presets of every task and builds the chosen one, and `LicenseConsent` refuses a model needing a licensed module until the user accepts its license.

## Components

| Component | Description |
| --- | --- |
| [license_consent.py](./license_consent.py) | `LicenseConsent` records the licensed modules the user accepted in this session and refuses models needing others. |
| [selector.py](./selector.py) | `ModelSelector` lists the presets of every task, reads a saved or sent `ModelSelection` into a `ModelSetup` and builds the model of a chosen preset with its overrides applied. |
