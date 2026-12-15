# data_types

## Overview

Plain data types shared by the other packages. They carry no knowledge of models, media or results, and this package imports none of the others.

## Components

| Component | Description |
| --- | --- |
| [arrays.py](./arrays.py) | Type aliases of NumPy arrays (`BoolArray`, `UInt8Array`, `Int32Array`, `IntArray`, `FloatArray`). |
| [image_size.py](./image_size.py) | `ImageSize` holds the pixel size of an image or a video frame. |
| [json_value.py](./json_value.py) | Type aliases of parsed JSON (`JsonValue`, `JsonObject`). |
