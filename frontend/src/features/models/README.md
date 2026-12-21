# models

## Overview

Model selection, model library, license consent and access to weights shared on request on Hugging Face.

## Components

| Component | Responsibility |
|---|---|
| [ApprovalRequest.tsx](ApprovalRequest.tsx) | Where the request for weights shared on request stands, with what is left to do. |
| [CarFrameStrip.tsx](CarFrameStrip.tsx) | Three video frames of a driving car, each tagged, for the tracking choice. |
| [HubAccessDialog.tsx](HubAccessDialog.tsx) | Dialog leading through the Hugging Face login and the owner's approval of weights shared on request. |
| [ModelBenchmarkChart.tsx](ModelBenchmarkChart.tsx) | Chart comparing model benchmarks. |
| [ModelLibraryDialog.tsx](ModelLibraryDialog.tsx) | Dialog browsing and choosing models. |
| [ModelPanel.tsx](ModelPanel.tsx) | Model settings of the setup pane. |
| [Models.css](Models.css) | Styles of model selection, the model library and license consent. |
| [SegmentationUsageFields.tsx](SegmentationUsageFields.tsx) | What a segmentation model segments and whether it tracks objects through videos. |
| [TargetPicker.tsx](TargetPicker.tsx) | Field choosing what a segmentation model segments, from a table picturing each target. |
| [TrackingPicker.tsx](TrackingPicker.tsx) | Field choosing whether objects are found in each video frame separately or tracked, pictured on three frames. |
| [TwoCars.tsx](TwoCars.tsx) | Two cars side by side, for the pictures of the segmentation targets. |
| [useHubAccessGate.tsx](useHubAccessGate.tsx) | Checks that the weights of a model can be downloaded before using it, asking to log in when needed. |
| [useLicenseGate.tsx](useLicenseGate.tsx) | Asks for license consent before using a licensed model. |
| [useModelSelection.ts](useModelSelection.ts) | Switches the model, its preset or its usage, once every license it needs is accepted and its weights can be downloaded. |
| [useWeightsAccessRequest.tsx](useWeightsAccessRequest.tsx) | Asks to log in to Hugging Face when recognition waits for the weights of the chosen model, then resumes it. |
