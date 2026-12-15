# licensing

## Overview

Optional modules of restrictive licenses: a model reports the `LicensedDependency` modules it needs, and `LicenseConsent` of `model_selection/` refuses it until the user accepts the license.

## Components

| Component | Description |
| --- | --- |
| [dependency.py](./dependency.py) | `LicensedDependency` enumerates optional modules of restrictive licenses (Ultralytics, AGPL-3.0) with their terms and install command. |
