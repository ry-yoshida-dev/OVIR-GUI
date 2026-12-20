# inference

## Overview

Run controls and inference settings.

## Components

| Component | Responsibility |
|---|---|
| [InferControl.tsx](InferControl.tsx) | Run button and its options; the button says why while it is disabled. |
| [Inference.css](Inference.css) | Styles of the run controls and inference settings. |
| [InferProgress.tsx](InferProgress.tsx) | Progress of the running inference under the run button, with its cancel button. |
| [InferenceModeSettings.tsx](InferenceModeSettings.tsx) | Settings of the inference mode. |
| [InferenceSettings.tsx](InferenceSettings.tsx) | Inference settings of the current task. |
| [PoolingPicker.tsx](PoolingPicker.tsx) | Field choosing whether the patches of each input count as the model weighs them or all alike, each pictured and the trained one marked. |
| [TilingPicker.tsx](TilingPicker.tsx) | Field choosing the grids of tiles a classifier also looks at besides the whole picture, several at once, each pictured. |
| [useInferenceProgress.ts](useInferenceProgress.ts) | Progress of the running inference with the time it still takes, also put in the title of the browser's tab. |
| [useInfer.ts](useInfer.ts) | Starts inference in the chosen mode; a whole-video run starts from the shown frame and plays along. |
