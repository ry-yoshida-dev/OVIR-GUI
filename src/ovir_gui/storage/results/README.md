# results

## Overview

Saves the results that the [`result_library`](../../result_library/README.md) package keeps to the folder `results` of the data directory: `profiles.json` lists the profiles, and each image or run of 256 video frames of a profile has its own part file. Starting reads only the profiles; the parts of a media file are read when the file is opened, so what was recognized on files closed long ago costs no time or memory. A save captures on the owning thread only what changed since the previous capture, and on the writing thread writes only the parts whose pictures changed. Results saved by earlier versions in the single archive `results.ovirresults` are still loaded and move into the folder at the first save.

## Components

| Component | Description |
| --- | --- |
| [archive.py](./archive.py) | `ResultsArchive` is a ZIP file of results with `manifest.json` and the packed mask bits: each part of the folder, and the single archive of earlier versions. |
| [capturer.py](./capturer.py) | `ResultsCapturer` captures the results for writing, taking again only the catalogs and media files whose revision changed. |
| [captured_catalog.py](./captured_catalog.py) | `CapturedCatalog` holds the results of one profile captured for writing, by media file. |
| [folder.py](./folder.py) | `ResultsFolder` loads the index and, for the media files being opened, the parts of the results folder, moves damaged parts out, keeps those that cannot be opened for now, lists the media files with results, and writes only the parts whose pictures changed, deleting those whose pictures are gone. |
| [manifest_reader.py](./manifest_reader.py) | `ResultsManifestReader` rebuilds results from the index, the parts and the archive of earlier versions. |
| [manifest_writer.py](./manifest_writer.py) | `ResultsManifestWriter` converts the profiles into the index and the pictures of one part into its manifest and packed mask bits. |
| [recorded_media.py](./recorded_media.py) | `RecordedMedia` is a media file listed in a manifest, compared with the file as it is now. |
| [restored_media.py](./restored_media.py) | `RestoredMedia` holds the results read of media files being opened, before they are added to the live results. |
| [restored_part.py](./restored_part.py) | `RestoredPart` holds the pictures read back from one part and whether any were dropped. |
| [saved_media.py](./saved_media.py) | `SavedMedia` is a media file the folder holds results of, with the room they take. |
| [set_aside_parts.py](./set_aside_parts.py) | `SetAsideParts` names the damaged parts moved out of the folder while loading. |
| [snapshot.py](./snapshot.py) | `ResultsSnapshot` holds every stored result captured for writing, detached from the live results. |
| [store.py](./store.py) | `ResultsStore` loads and saves the results of a data directory, moving the archive of earlier versions into the folder and setting unreadable results aside. |
| [written_media.py](./written_media.py) | `WrittenMedia` records what the folder holds for one media file of one profile. |
