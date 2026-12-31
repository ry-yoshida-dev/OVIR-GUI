# Changelog

All notable changes are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/); before 1.0.0, a minor version may break
the API.

## [Unreleased]

### Changed

- ModelDownloader 0.8.0 and ImageEncoding 0.7.0 are needed.

### Fixed

- The hint shown without Ultralytics installs with `uv` from the index of these packages, since `pip` can take packages of
  the same names from PyPI, and names the CLIP that `uv` takes from GitHub only when it is named.

## [0.3.0] - 2026-12-28

### Changed

- Classification, detection and segmentation run on `open-vocabulary-classification` 0.3.0, `open-vocabulary-detector`
  0.4.0 and `open-vocabulary-segmentation` 0.3.0, with `inference-engine` 0.6.0 and `image-encoding` 0.3.0 or later.
- **Breaking:** the models segmenting every region are named `mask_generation/<family>` instead of `generation/<family>`,
  as their presets are. Sessions and results saved with the former name are not converted.

## [0.2.0] - 2026-12-28

### Changed

- The access token of the printed address is checked by `AccessGuard` of the `web-auth-server` package.
- Classification, detection and segmentation run on `open-vocabulary-classification`, `open-vocabulary-detector` and
  `open-vocabulary-segmentation` 0.2.0. The presets, saved data and results are unchanged. These libraries load most
  checkpoints at one declared revision and check their files, so a checkpoint cached at another revision is downloaded
  again. Pictures are resized for classification on the device of the model, so scores on a GPU differ slightly.
- `ovir_gui.data_types.ImageSize` is that of the `image-tools` package, which replaces `image-size`.
- **Breaking:** classes of `ovir_gui` are named after what they do, and their modules with them. The interface, the options
  and saved data are unchanged.

  | In `ovir_gui` | Before | After |
  | ------------- | ------ | ----- |
  | `batch.output_folder_checker` | `OutputFolderCheck` | `OutputFolderChecker` |
  | `batch` | `SettingsTransfer` | `SettingsCopier` |
  | `inference` | `AppleGpuMemoryLimit` | `AppleGpuMemoryLimiter` |
  | `inference.execution.picture_shrinker` | `PictureShrinking` | `PictureShrinker` |
  | `inference.model_settings.mark_model_resolver` | `MarkReading` | `MarkModelResolver` |
  | `inference.recognition_parts.marked_object_recognizer` | `MarkedObjects` | `MarkedObjectRecognizer` |
  | `inference.recognition_parts.mask_instance_collector` | `MaskInstances` | `MaskInstanceCollector` |
  | `media` | `BrightnessScaling` | `BrightnessScaler` |
  | `media` | `PictureReadAhead` | `PicturePrefetcher` |
  | `storage.files.abandoned_partial_remover` | `AbandonedPartials` | `AbandonedPartialRemover` |
  | `storage.files.unreadable_file_namer` | `UnreadableName` | `UnreadableFileNamer` |
  | `storage.results.capturer` | `ResultsCapture` | `ResultsCapturer` |
  | `workspace` | `DeferredSave` | `DeferredSaver` |
  | `workspace` | `InferenceRunner` | `InferenceCoordinator` |
  | `workspace.counting.finding_counter` | `FindingTally` | `FindingCounter` |
  | `workspace.open_media.file_watcher` | `OpenFileWatch` | `OpenFileWatcher` |

## [0.1.0] - 2026-12-27

### Fixed

- The name of a class being typed is kept when the class added just before it appears; it was cleared, and Enter then
  added nothing.

### Changed

- Classification, detection and segmentation run on `open-vocabulary-classification`, `open-vocabulary-detector` and
  `open-vocabulary-segmentation` 0.1.0. The interface, the presets and saved results are unchanged.
- `ovir_gui.data_types.ImageSize` is that of the `image-size` package. Its `text` property is gone.
