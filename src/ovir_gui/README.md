# ovir_gui

## Overview

Python package of OVIR-GUI: a FastAPI server (`web/`) serving the React frontend, or the batch run of `ovir-gui run` (`batch/`), driving the `Workspace` (`workspace/`), which loads media, builds prompts, runs the chosen model and keeps, reviews, analyzes, stores and exports its results.

## Components

| Component | Description |
| --- | --- |
| [analysis/](./analysis/README.md) | Class, picture and class-relation statistics of results and model-to-model comparison. |
| [batch/](./batch/README.md) | `BatchRunner` recognizing and exporting media through the `Workspace` without the web server, for `ovir-gui run`. |
| [cli/](./cli/README.md) | `CommandLine` parsing of the `ovir-gui` arguments into `LaunchOptions`, or into `RunOptions` for `ovir-gui run`. |
| [data_types/](./data_types/README.md) | Array, image size and JSON types shared by the other packages. |
| [export/](./export/README.md) | `ResultExporter` and the writers saving results as tables, box/segmentation labels, masks, class folders and annotated media. |
| [external_programs/](./external_programs/README.md) | External programs made available at start: FFmpeg for torchcodec, downloaded on Windows. |
| [inference/](./inference/README.md) | Model settings and loaded recognizers of every task, with presets, weights, benchmarks, compute settings and licensing. |
| [media/](./media/README.md) | Image and video files, frame keys, frame sampling and pixel loading. |
| [prompting/](./prompting/README.md) | Library-independent prompts built from class phrases and reference boxes. |
| [result_library/](./result_library/README.md) | `ResultLibrary` keeping the latest result of every picture per model profile. |
| [results/](./results/README.md) | Library-independent result types (`FrameResult`, instances, masks, boxes and findings). |
| [review/](./review/README.md) | `ClassThresholds` hiding low-confidence findings per class without recognizing again. |
| [storage/](./storage/README.md) | On-disk stores of class sets, thresholds, results and the session. |
| [vocabulary/](./vocabulary/README.md) | Class definitions and the class list remembered between runs. |
| [web/](./web/README.md) | FastAPI application, routes and launcher serving the React frontend. |
| [wording/](./wording/README.md) | `CountedNoun` writing counts with singular or plural nouns in user-facing messages. |
| [workspace/](./workspace/README.md) | `Workspace` state of the open media, classes, inference jobs and exports shared by the web routes. |
| [\_\_main\_\_.py](./__main__.py) | `main` entry point of the `ovir-gui` command: parses the command line, then makes FFmpeg available and starts the web server, or runs the batch. |
