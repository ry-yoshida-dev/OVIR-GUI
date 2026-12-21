# canvas

## Overview

Picture viewer of the center pane.

## Components

| Component | Responsibility |
|---|---|
| [BoxShape.tsx](BoxShape.tsx) | Reference box drawn over a picture as SVG. |
| [car-pictures/](car-pictures/README.md) | Small pictures of a car that show what a setting draws. |
| [Canvas.css](Canvas.css) | Styles of the picture viewer, its view settings and the car pictures explaining settings. |
| [CopyPictureButton.tsx](CopyPictureButton.tsx) | Copies the shown picture with its annotations. |
| [PlayerErrorBoundary.tsx](PlayerErrorBoundary.tsx) | Catches video player errors so the viewer can fall back. |
| [ResultViewer.tsx](ResultViewer.tsx) | Shows the current picture or video frame with its findings. |
| [ViewSettings.tsx](ViewSettings.tsx) | How findings are drawn on the pictures, chosen by picture. |
| [ZoomableImage.tsx](ZoomableImage.tsx) | Zoomable and pannable image with a canvas layer of findings and an SVG overlay. |
| [viewerDrawing.ts](viewerDrawing.ts) | Interface for drawing prompts on the viewer. |
