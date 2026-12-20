# previews

## Overview

Images sent to the browser: `PicturePreviewCache` keeps images and video frames encoded as JPEG, with thumbnails kept apart from the pictures of the viewer, `PictureInfo` holds the size of an image file, `FileVersions` gives the versions of the open files that the media list names their pictures by, and `ImagePreview` answers an encoded image as a cached response.

## Components

| Component | Description |
| --- | --- |
| [cache.py](./cache.py) | `PicturePreviewCache` caches images and video frames encoded as JPEG for the browser. |
| [file_versions.py](./file_versions.py) | `FileVersions` remembers the versions of the open files that name their pictures, reading them again every few seconds. |
| [image.py](./image.py) | `ImagePreview` is an encoded image a browser can display, answered as a response cached for a day or asked for again before every use. |
| [key.py](./key.py) | `PreviewKey` names one encoded picture by file version, frame and size, and gives its `ETag`. |
| [latest.py](./latest.py) | `LatestPreviews` keeps the encoded pictures used last in memory, up to a number of bytes. |
| [picture_info.py](./picture_info.py) | `PictureInfo` holds the version and upright size of an image file. |
