# files

## Overview

File formats of OVIR-GUI the stores read and write through: settings files read as absent when damaged, per-task settings files and ZIP archives described by a manifest. The general primitives come from FileHandler (`file_handler`): every file is replaced atomically through `AtomicFile`, the settings stores read and write through `LenientJsonFile`, built on `JsonFile`, with fields checked by `JsonFieldReader` (per-task settings through `TaskSettingsFile`), names of files follow `FileNameSanitizer`, and the ZIP archives read their manifest through `ZipManifest`.

## Components

| Component | Description |
| --- | --- |
| [abandoned_partial_remover.py](./abandoned_partial_remover.py) | `AbandonedPartialRemover` deletes the partial files a crash left behind. |
| [lenient_json.py](./lenient_json.py) | `LenientJsonFile` reads a JSON object of settings as absent when the file is missing or damaged, so the defaults apply. |
| [task_settings.py](./task_settings.py) | `TaskSettingsFile` stores one settings object per task in a JSON file, reading every task on its own. |
| [unreadable_file_namer.py](./unreadable_file_namer.py) | `UnreadableFileNamer` names saved files that could not be loaded, keeping them beside their original name. |
| [zip_manifest.py](./zip_manifest.py) | `ZipManifest` reads a ZIP file described by a JSON manifest, reporting every parse failure as `ValueError`. |
