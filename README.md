# OVIR-GUI

## Overview

OVIR-GUI (Open-Vocabulary Image Recognition GUI) is a browser interface to run, review, compare and export
open-vocabulary classification, detection and segmentation on images and videos. Classes are written as text prompts
or drawn as reference boxes on example images, and every model shipped as a preset by
[OpenVocabularyClassification](https://github.com/ry-yoshida-dev/OpenVocabularyClassification),
[OpenVocabularyDetector](https://github.com/ry-yoshida-dev/OpenVocabularyDetector) and
[OpenVocabularySegmentation](https://github.com/ry-yoshida-dev/OpenVocabularySegmentation) can be selected. Videos are
played with the [VideoPlayerUI](https://github.com/ry-yoshida-dev/VideoPlayerUI) player, results are exported in
common annotation formats, and other web applications can embed the interface.

![Detection of six text prompts with Grounding DINO, showing the boxes on one image and the confidence of every class across a folder](docs/screenshot.webp)

<sub>Photo: [Retired electrician](https://commons.wikimedia.org/wiki/File:Moscow_bicycle_parade_2026-05-24_pedestrians_10.jpg), CC0, via Wikimedia Commons.</sub>

The server runs on this machine, and only the browser opening the printed address (it carries an access token) can use
it.

On a computer shared with others, keep the address to yourself, and do not open pages other users serve on another port
of the same host in that browser: browsers send the access cookie to every port of a host.

## Installation

Python 3.13 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/) are needed; uv downloads a fitting
Python itself when none is installed. Run the commands in a copy of this repository:

```bash
uv sync                # the dependency versions tested in CI, from uv.lock
```

`uv pip install -e . --extra-index-url https://ry-yoshida-dev.github.io/python-index/simple/` also works, but takes the
newest release of every dependency instead; the own packages come from that
[package index](https://github.com/ry-yoshida-dev/python-index).

YOLO-World and YOLOE run on [Ultralytics](https://www.ultralytics.com/license), which is licensed under AGPL-3.0, so it
is not installed by default. Install it only if your use complies with AGPL-3.0 or you hold an Ultralytics Enterprise
License:

```bash
uv sync --extra ultralytics
```

You are asked to accept the license the first time one of these models is chosen; delete `license_consent.json` in the
data directory to withdraw it. OVIR-GUI grants no license to Ultralytics or its weights, and its authors accept no
responsibility for how they are used.

Videos the browser cannot play (such as ProRes) are re-encoded with FFmpeg. On macOS and Linux, install it yourself
(`brew install ffmpeg`, `sudo apt install ffmpeg`); on Windows, `ovir-gui` offers to download a GPL-3.0 build from
[gyan.dev](https://github.com/GyanD/codexffmpeg). Without FFmpeg such videos are shown as frames decoded by the server.

## Usage

Run the commands below in the environment of the installation (`uv run ovir-gui ...`, or after activating `.venv`).

```bash
ovir-gui ~/footage            # open a folder of images and videos
ovir-gui --port 8080 --no-browser
```

Open the address printed in the terminal. On a remote machine, keep the default loopback host and forward the port
(`ssh -L 8000:localhost:8000 host`); a server reachable from other computers (`--host 0.0.0.0`) warns at start, and
`--root <folder>` limits the folders the browser may list, open and export into. `ovir-gui --help` lists every option.

To recognize and export without the web server, for example overnight on a server, use `ovir-gui run`. Options left out
take the settings last used in the GUI with the same data directory (task, model and its options, classes, frame step,
class minimums and duplicate suppression), so a setup decided in the GUI can be run again; the run only reads the data
directory and leaves the GUI's open media, results and session as they are. A picture the model fails on is left out:
the others are exported, and the run ends with the list of failed pictures and a non-zero exit status.
The output folder is checked before the model is loaded. If an export fails all the same, for example on a full disk,
the results are kept in a temporary folder and the run prints the command opening them in the GUI.
`ovir-gui run --help` lists the options and export formats.

```bash
ovir-gui run ~/images --task detection --classes "cat,dog" --export coco --out ./export
ovir-gui run ~/footage --out ./export   # task, model and classes last used in the GUI
ovir-gui run ~/images --classes person --min-confidence 0.5 --export yolo --out ./people
```

Classes, results, uploads and the last session are kept in the data directory: `ovir_gui_data` in the folder
`ovir-gui` is started from, printed at start. Started from another folder it opens another, empty one; to have the
same results everywhere, always name one directory:

```bash
ovir-gui --data-dir ~/ovir_gui_data
```

Files uploaded from a browser are kept in the data directory until **Delete Closed Uploads** in the **+** menu of the
media list deletes those no task has open. Playable copies of videos the browser cannot decode are deleted on their
own, least recently played first, once they take more than 10 GB.

To embed the interface in another application, start the server with the origin of the embedding page and a fixed
token, as described in [docs/embedding.md](docs/embedding.md):

```bash
OVIR_GUI_TOKEN=a-long-random-secret ovir-gui --no-browser --embed-origin http://localhost:3000
```

## Development

The built frontend is committed, so running the server needs no Node.js. After changing the frontend, build it again
as described in [frontend/README.md](frontend/README.md). The VideoPlayerUI packages come from the tarballs of one of
its GitHub releases; to update them, point both `@video-player-ui` dependencies of `frontend/package.json` at a newer
release.
