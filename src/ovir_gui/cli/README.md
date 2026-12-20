# cli

## Overview

Command-line interface of the `ovir-gui` command, parsed into the `LaunchOptions` that `__main__.py` hands to the web launcher, or, after the `run` subcommand, into the `RunOptions` it hands to the batch run. `ovir-gui --help` and `ovir-gui run --help` list every option.

## Components

| Component | Description |
| --- | --- |
| [command_line.py](./command_line.py) | `CommandLine` defines and parses the arguments of the `ovir-gui` command, handing those after `run` to `RunCommandLine`. |
| [launch_options.py](./launch_options.py) | `LaunchOptions` holds what the command line asks to start. |
| [run_command_line.py](./run_command_line.py) | `RunCommandLine` defines and parses the arguments of `ovir-gui run`. |
| [run_options.py](./run_options.py) | `RunOptions` holds what `ovir-gui run` asks to recognize and export. |

## Examples

```bash
ovir-gui ~/videos --port 8000
ovir-gui image.jpg --host 0.0.0.0 --no-browser --data-dir ./data
ovir-gui --host 0.0.0.0 --root /data/images --root /data/exports
ovir-gui --download-ffmpeg
ovir-gui run ~/images --task detection --classes "cat,dog" --export coco --out ./export
ovir-gui run clip.mp4 --classes-file classes.txt --frame-step 10 --out ./export --data-dir ./data
ovir-gui run ~/images --classes person --min-confidence 0.5 --export yolo --out ./people
OVIR_GUI_TOKEN=a-long-random-secret ovir-gui --no-browser --embed-origin http://localhost:3000
```
