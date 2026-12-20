# external_programs

## Overview

How OVIR-GUI uses the external programs it needs besides its Python dependencies, made available before the packages that use them are imported. Nothing here imports the rest of `ovir_gui`.

## Components

| Component | Description |
| --- | --- |
| [ffmpeg.py](./ffmpeg.py) | Wording and download folder of the FFmpeg that [FFmpegInstaller](https://github.com/ry-yoshida-dev/FFmpegInstaller) makes available for torchcodec. |
