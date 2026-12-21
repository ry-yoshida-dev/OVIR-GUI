# car-pictures

## Overview

Small pictures of a car that show what a setting draws, used by the view, model, inference and export settings. Styled by [../Canvas.css](../Canvas.css).

## Components

| Component | Responsibility |
|---|---|
| [Car.tsx](Car.tsx) | The car: body, window and wheels. |
| [CarBox.tsx](CarBox.tsx) | Box of a finding, by default around the car. |
| [CarMask.tsx](CarMask.tsx) | Mask over the car in one of three tones. |
| [CarScorePanel.tsx](CarScorePanel.tsx) | Small panel of score bars in the corner of the picture. |
| [FrameKey.tsx](FrameKey.tsx) | Legend key of an inferred or estimated frame box. |
| [FrameTimeline.tsx](FrameTimeline.tsx) | Strip of video frames with inferred and estimated boxes. |
| [ModelKey.tsx](ModelKey.tsx) | Legend key of the shown or compared model. |
| [Picture.tsx](Picture.tsx) | The picture frame every drawing is placed in. |
| [Placed.tsx](Placed.tsx) | Places a car-sized drawing at an offset and scale. |
| [Tag.tsx](Tag.tsx) | Label of a finding. |
| [carShape.ts](carShape.ts) | Shape of the car and the look shared by the drawings. |
