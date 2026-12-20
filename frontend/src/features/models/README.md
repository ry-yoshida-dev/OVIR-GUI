# models

## Overview

Model selection, model library, license consent and access to weights shared on request on Hugging Face.

## Components

| Component | Responsibility |
|---|---|
| [HubAccessDialog.tsx](HubAccessDialog.tsx) | Dialog leading through the Hugging Face login and the owner's approval of weights shared on request. |
| [ModelBenchmarkChart.tsx](ModelBenchmarkChart.tsx) | Chart comparing model benchmarks. |
| [ModelLibraryDialog.tsx](ModelLibraryDialog.tsx) | Dialog browsing and choosing models. |
| [ModelPanel.tsx](ModelPanel.tsx) | Model settings of the setup pane. |
| [Models.css](Models.css) | Styles of model selection, the model library and license consent. |
| [SegmentationUsageFields.tsx](SegmentationUsageFields.tsx) | What a segmentation model segments and whether it tracks objects through videos. |
| [TargetPicker.tsx](TargetPicker.tsx) | Field choosing what a segmentation model segments, from a table picturing each target. |
| [TrackingPicker.tsx](TrackingPicker.tsx) | Field choosing whether objects are found in each video frame separately or tracked, pictured on three frames. |
| [useHubAccessGate.tsx](useHubAccessGate.tsx) | Checks that the weights of a model can be downloaded before using it, asking to log in when needed. |
| [useLicenseGate.tsx](useLicenseGate.tsx) | Asks for license consent before using a licensed model. |
| [useModelSelection.ts](useModelSelection.ts) | Switches the model, its preset or its usage, once every license it needs is accepted and its weights can be downloaded. |
| [useWeightsAccessRequest.tsx](useWeightsAccessRequest.tsx) | Asks to log in to Hugging Face when recognition waits for the weights of the chosen model, then resumes it. |
