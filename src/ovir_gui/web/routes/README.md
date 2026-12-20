# routes

## Overview

Request handlers of the JSON API, grouped by what the user does: editing classes, opening and showing media, drawing on pictures, recognizing, exporting and embedding. Each group registers its routes on the FastAPI application with the shared `WebContext`.

## Components

| Component | Description |
| --- | --- |
| [classes.py](./classes.py) | `ClassRoutes` handles requests editing classes, phrases, reference images and saved class sets. |
| [embedding.py](./embedding.py) | `EmbeddingRoutes` tells the frontend its parent origins and serves polygon documents of the results. |
| [export.py](./export.py) | `ExportRoutes` handles requests exporting the stored results, cancelling the running export and downloading the files the last export wrote. |
| [media.py](./media.py) | `MediaRoutes` handles opening, closing, undoing and redoing that, showing and uploading media, counting and deleting the uploads no task has open, previews, video playback and playable copies, sampling, background recognition and folder listings. |
| [model_hub.py](./model_hub.py) | `ModelHubRoutes` tells whether the weights of a model can be downloaded, handles logging in to and out of Hugging Face, cancelling a browser login, and goes on with or leaves the recognition waiting for a login. |
| [picture_prompts.py](./picture_prompts.py) | `PicturePromptRoutes` handles drawing exemplar boxes and object marks on the open pictures. |
| [recognition.py](./recognition.py) | `RecognitionRoutes` handles reading the state, choosing task and model, accepting licenses of optional modules, listing and deleting downloaded weights, running recognitions, and reviewing (with undo and redo of keeping and rejecting findings) and comparing results. |
