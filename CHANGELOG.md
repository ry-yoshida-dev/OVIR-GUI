# Changelog

All notable changes are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/); before 1.0.0, a minor version may break
the API.

## [Unreleased]

### Changed

- The access token of the printed address is checked by `AccessGuard` of the `web-auth-server` package.

## [0.1.0] - 2026-12-27

### Fixed

- The name of a class being typed is kept when the class added just before it appears; it was cleared, and Enter then
  added nothing.

### Changed

- Classification, detection and segmentation run on `open-vocabulary-classification`, `open-vocabulary-detector` and
  `open-vocabulary-segmentation` 0.1.0. The interface, the presets and saved results are unchanged.
- `ovir_gui.data_types.ImageSize` is that of the `image-size` package. Its `text` property is gone.
