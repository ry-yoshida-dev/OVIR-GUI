# media_copies

## Overview

Folders in the data directory holding copies of media files: `UploadStore` receives the images and videos uploaded from a browser and deletes them on request, and `PlaybackStore` caches browser-playable copies of videos, deleting the least recently played beyond a size limit.

## Components

| Component | Description |
| --- | --- |
| [playback.py](./playback.py) | `PlaybackStore` caches browser-playable copies of videos in `playback`, keyed by the source path, size and modification time, and deletes the least recently played ones beyond a size limit, never those of kept videos. |
| [uploads.py](./uploads.py) | `UploadStore` is the default folder `uploads` receiving images and videos sent from a browser, streamed to disk, lists the stored files and deletes them with the folders they leave empty. |
