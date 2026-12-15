# analysis

## Overview

Summaries of stored recognition results for the Statistics window: per-class, per-picture and class-relation statistics of one model profile, and the comparison of two profiles of the same task. It does not run models.

## Components

| Component | Description |
| --- | --- |
| [statistics/](./statistics/README.md) | Statistics of the reviewed findings of one profile: per class, per picture and the class relations. |
| [comparison/](./comparison/README.md) | Comparison of the kept findings of two profiles of one task, per class and per picture. |
| [class_matrix.py](./class_matrix.py) | `ClassMatrix` counts every ordered pair of classes. |
| [finding_table.py](./finding_table.py) | `FindingTable` holds the findings of some pictures in columns, with what the review decided about each. |
| [instance_matcher.py](./instance_matcher.py) | `InstanceMatcher` finds the overlapping instances of one picture, and pairs those of two models one-to-one. |
| [overlapping_pairs.py](./overlapping_pairs.py) | `OverlappingPairs` holds pairs of instances with their overlap. |
| [snapshot.py](./snapshot.py) | `AnalysisSnapshot` holds the results and review settings of one moment, analyzed on another thread. |
