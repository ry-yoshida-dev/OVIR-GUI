# weights

## Overview

Downloaded checkpoints: `WeightsStorage` finds the weights of presets in the Hugging Face hub cache and the Ultralytics directories, sizes them as `StoredWeights` and deletes them. `DeclaredWeights` names the checkpoints of the model libraries by their hub ids.

## Components

| Component | Description |
| --- | --- |
| [declared.py](./declared.py) | `DeclaredWeights` finds the weights the model libraries declare: their hub id by the name of a library, and whether every declared file is stored at the declared revision. |
| [hub_snapshot.py](./hub_snapshot.py) | `HubSnapshot` tells whether a cached revision of a repository holds every file a model is loaded from, for weights no library declares. |
| [storage.py](./storage.py) | `WeightsStorage` finds, checks, sizes and deletes downloaded weights in the Hugging Face hub cache (through `huggingface_hub`, keeping files shared with other repositories) and the Ultralytics directories. |
| [stored.py](./stored.py) | `StoredWeights` holds the weights path and disk size of one downloaded checkpoint. |
