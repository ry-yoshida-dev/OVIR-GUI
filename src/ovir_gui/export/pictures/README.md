# pictures

## Overview

The pictures an export writes: each exported picture, which of its findings are exported and its image file.

## Components

| Component | Description |
| --- | --- |
| [files.py](./files.py) | `PictureFiles` provides the image file of every exported picture, writing one for video frames and for images clashing by name, and remembers the unreadable ones. |
| [identity.py](./identity.py) | `PictureIdentity` enumerates what a format refers to a picture by, deciding when two pictures clash. |
| [item.py](./item.py) | `ExportItem` describes one picture as it is exported. |
| [names.py](./names.py) | `PictureNames` gives every exported picture a name unique in the export. |
| [selection.py](./selection.py) | `ExportSelection` holds which stored findings of a picture are exported. |
| [targets.py](./targets.py) | `ExportTargets` reserves the files an export writes, never the same twice and never an open media file, and replaces an earlier file only once the new one is complete. |
