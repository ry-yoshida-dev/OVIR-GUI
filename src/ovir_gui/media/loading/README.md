# loading

## Overview

Reading the pixels of pictures for recognition and export. `PictureLoader` reads images and sampled video frames, streaming each video once for all requested frames, and returns a `LoadedPicture` per picture; images are read as `LoadedImage`s, upright according to their EXIF orientation.

## Components

| Component | Description |
| --- | --- |
| [image.py](./image.py) | `LoadedImage` holds an image read from disk, upright according to its EXIF orientation, and sets how large an image may be. |
| [loader.py](./loader.py) | `PictureLoader` reads the pixels of images and video frames, streaming each video once for all requested frames. |
| [too_large.py](./too_large.py) | `PictureTooLargeError` reports an image with more pixels than are read into memory. |
| [picture.py](./picture.py) | `LoadedPicture` is one picture read by `PictureLoader`: its pixels or the error that kept it from being read. |
