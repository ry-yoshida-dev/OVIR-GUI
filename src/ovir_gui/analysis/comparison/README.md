# comparison

## Overview

Comparison of the kept findings of two profiles of one task, per class and per picture. `ProfileComparison` pairs the kept findings as `FindingMatches` and reports `ClassComparison`s, `PictureDisagreement`s and, for classifications, a confusion `ClassMatrix`.

## Components

| Component | Description |
| --- | --- |
| [finding_matches.py](./finding_matches.py) | `FindingMatches` holds the kept findings two models agree on: classes of a picture, or instances paired by overlap. |
| [match_counts.py](./match_counts.py) | `MatchCounts` holds the kept findings of two models and how many they agree on, the base of the per-class and per-picture counts. |
| [per_class.py](./per_class.py) | `ClassComparison` holds the kept findings of one class by the shown and the compared model, with their agreement and matched overlap. |
| [per_picture.py](./per_picture.py) | `PictureDisagreement` holds the kept findings of two models on one picture. |
| [profile.py](./profile.py) | `ProfileComparison` compares the kept findings of two profiles of one task on the pictures both recognized. |
