# loading

## Overview

Reading the pixels of pictures for recognition and export. `PictureLoader` reads images and sampled video frames, streaming each video once for all requested frames, and returns a `LoadedPicture` per picture; images are read as `LoadedImage`s, upright according to their EXIF orientation. `PictureReadAhead` decodes them on a thread of its own ahead of the recognition.

## Components

| Component | Description |
| --- | --- |
| [brightness_scaling.py](./brightness_scaling.py) | `BrightnessScaling` fits grayscale pictures of more than 8 bits per pixel into 8 bits, from their darkest to their brightest pixel. |
| [image.py](./image.py) | `LoadedImage` holds an image read from disk, upright according to its EXIF orientation and on white where it is transparent, and sets how large an image may be. |
| [loader.py](./loader.py) | `PictureLoader` reads the pixels of images and video frames, streaming each video once for all requested frames. |
| [read_ahead.py](./read_ahead.py) | `PictureReadAhead` reads pictures on a thread of its own a bounded number ahead of their use, in their order, and stops at once when closed; the bound can change while it reads. |
| [too_large.py](./too_large.py) | `PictureTooLargeError` reports an image with more pixels than are read into memory. |
| [picture.py](./picture.py) | `LoadedPicture` is one picture read by `PictureLoader`: its pixels or the error that kept it from being read. |
