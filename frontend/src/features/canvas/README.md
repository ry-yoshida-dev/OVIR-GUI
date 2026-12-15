# canvas

## Overview

Picture viewer of the center pane.

## Components

| Component | Responsibility |
|---|---|
| [BoxShape.tsx](BoxShape.tsx) | Box drawn over a picture. |
| [CopyPictureButton.tsx](CopyPictureButton.tsx) | Copies the shown picture with its annotations. |
| [MaskShape.tsx](MaskShape.tsx) | Mask outline drawn over a picture. |
| [PlayerErrorBoundary.tsx](PlayerErrorBoundary.tsx) | Catches video player errors so the viewer can fall back. |
| [ResultViewer.tsx](ResultViewer.tsx) | Shows the current picture or video frame with its findings. |
| [CarPictures.tsx](CarPictures.tsx) | Small pictures of a car that show what a setting draws, used by the view and model settings. |
| [ViewSettings.tsx](ViewSettings.tsx) | How findings are drawn on the pictures, chosen by picture. |
| [ZoomableImage.tsx](ZoomableImage.tsx) | Zoomable and pannable image with an overlay. |
| [viewerDrawing.ts](viewerDrawing.ts) | Interface for drawing prompts on the viewer. |
