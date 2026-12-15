# results

## Overview

Saves the results that the [`result_library`](../../result_library/README.md) package keeps to the archive `results.ovirresults` of the data directory.

## Components

| Component | Description |
| --- | --- |
| [archive.py](./archive.py) | `ResultsArchive` stores every result in one ZIP file with `manifest.json` and, with masks, `masks.npz`. |
| [manifest_reader.py](./manifest_reader.py) | `ResultsManifestReader` rebuilds a `ResultLibrary` from a manifest and its mask bits. |
| [manifest_writer.py](./manifest_writer.py) | `ResultsManifestWriter` converts a `ResultLibrary` into a `ResultsSnapshot` of a JSON manifest and packed mask bits. |
| [recorded_media.py](./recorded_media.py) | `RecordedMedia` is a media file listed in an archive, compared with the file as it is now. |
| [snapshot.py](./snapshot.py) | `ResultsSnapshot` holds every stored result converted for writing, detached from the live results. |
| [store.py](./store.py) | `ResultsStore` loads and saves the results archive `results.ovirresults` of a data directory, setting an unreadable archive aside. |
