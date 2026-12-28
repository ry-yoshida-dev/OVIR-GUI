# recognition_parts

## Overview

Parts that several recognizers of `models/` are built from: turning class queries and object marks into the prompts of the model libraries, collecting masks into results, reporting marked objects with the class queries, and following the stream of a video tracker.

## Components

| Component | Description |
| --- | --- |
| [detector_prompt_builder.py](./detector_prompt_builder.py) | `DetectorPromptBuilder` turns a `LabeledPrompt` into the prompt of `open_vocabulary_detector`, used by the detectors and the segmenters reading phrases. |
| [marked_object_recognizer.py](./marked_object_recognizer.py) | `MarkedObjectRecognizer` reports the objects marked on the pictures together with the instances of the class queries, loading the model reading the marks when needed. |
| [mask_instance_collector.py](./mask_instance_collector.py) | `MaskInstanceCollector` collects the masks found on one picture into its `FrameResult`. |
| [object_prompt_builder.py](./object_prompt_builder.py) | `ObjectPromptBuilder` turns an `ObjectMark` into the `ObjectPrompt` of `open_vocabulary_segmentation`, keeping the elements the model takes; used by the promptable segmenters and the object trackers. |
| [stream_position.py](./stream_position.py) | `StreamPosition` tells whether the next picture continues the streaming session of a tracker. |
