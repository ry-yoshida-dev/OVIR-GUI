# export

## Overview

Writing reviewed results to disk in the chosen format, optionally with annotated images and videos. The export jobs are planned and run by `workspace/`.

## Components

| Component | Description |
| --- | --- |
| [choices/](./choices/README.md) | What the export dialog lets the user choose: purpose, file format and crop settings. |
| [pictures/](./pictures/README.md) | The pictures an export writes: each exported picture, which of its findings are exported and its image file. |
| [preview/](./preview/README.md) | The label file an export would write for the shown picture, shown before exporting. |
| [writers/](./writers/README.md) | Writers of every export output: annotations, masks, crops, class folders, tables and annotated media. |
| [cancelled.py](./cancelled.py) | `ExportCancelled` is raised when an export stops because the user cancelled it, telling which files it removed or had replaced. |
| [failed.py](./failed.py) | `ExportFailed` is raised when an export could not be finished, after its files were removed, telling how many earlier ones it had replaced. |
| [finding_cells.py](./finding_cells.py) | `FindingCells` writes the cells describing one finding, the same way in every exported CSV table. |
| [label_fonts.py](./label_fonts.py) | `LabelFonts` finds a font holding the characters of a drawn label. |
| [listed_findings.py](./listed_findings.py) | `ListedFindingsWriter` writes the findings a result table lists, in display order, as CSV text. |
| [options.py](./options.py) | `ExportOptions` holds how and where results are written. |
| [output_snapshot.py](./output_snapshot.py) | `OutputSnapshot` notes what an output directory held before an export, so that a cancelled or failed export removes only the files and folders it created. |
| [overlay_renderer.py](./overlay_renderer.py) | `OverlayRenderer` draws a result over its picture as tinted masks, labeled boxes or top classes. |
| [placed_copies.py](./placed_copies.py) | `PlacedCopies` lists the files an output directory holds of every picture sorted by class, and removes those an export into the same directory made outdated. |
| [progress.py](./progress.py) | `ExportProgress` tells the stage and count an export reached and stops it at the next picture once cancelled, raising `ExportCancelled`. |
| [report.py](./report.py) | `ExportReport` describes what an export wrote. |
| [results.py](./results.py) | `ResultExporter` writes exported pictures in the chosen format with optional annotated images and videos, telling its progress, and removes the files it created when cancelled or failed. |
| [step.py](./step.py) | `ExportStep` is what an export is doing at one moment: its stage and how many pictures or frames of it are done. |
