# embedding

## Overview

Driving the interface from a page that frames it: `EmbeddingPolicy` lists the origins allowed to frame it, and `ObjectDocumentBuilder` builds the polygon documents handed to those pages.

## Components

| Component | Description |
| --- | --- |
| [described_picture.py](./described_picture.py) | `DescribedPicture` is a recognized picture to describe in a result document. |
| [object_document_builder.py](./object_document_builder.py) | `ObjectDocumentBuilder` builds the polygon documents handed to embedding applications. |
| [policy.py](./policy.py) | `EmbeddingPolicy` lists the origins of pages allowed to frame the interface and drive it with `postMessage`. |
