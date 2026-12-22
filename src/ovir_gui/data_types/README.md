# data_types

## Overview

Plain data types shared by the other packages. They carry no knowledge of models, media or results, and this package imports none of the others. The JSON types `JsonValue` and `JsonObject` are those of FileHandler (`file_handler`), and the NumPy array types (`BoolArray`, `UInt8Array`, `Int32Array`, `Int64Array`, `Float64Array`) are those of ArrayType (`array_type`), passed on here so every package names them in one place.

## Components

| Component | Description |
| --- | --- |
| [image_size.py](./image_size.py) | `ImageSize` holds the pixel size of an image or a video frame. |
