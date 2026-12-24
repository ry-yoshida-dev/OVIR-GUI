# gallery

## Overview

Galleries of the center pane.

## Components

| Component | Responsibility |
|---|---|
| [ClassificationGallery.tsx](ClassificationGallery.tsx) | Gallery of classified pictures, grouped by class or not. |
| [FindingOverlay.tsx](FindingOverlay.tsx) | Findings drawn over a gallery tile. |
| [Gallery.css](Gallery.css) | Styles shared by both galleries. |
| [GalleryEmpty.tsx](GalleryEmpty.tsx) | What a gallery shows before it has any picture. |
| [GalleryInspector.tsx](GalleryInspector.tsx) | Detail panel of the selected classified picture. |
| [galleryHeaderSlots.ts](galleryHeaderSlots.ts) | Places in the pane header where the gallery shows its picture count and sort button. |
| [GallerySection.tsx](GallerySection.tsx) | One group of tiles under its heading, drawing only the rows near the view. |
| [GalleryShell.tsx](GalleryShell.tsx) | Picture count, grouping and sort buttons in the pane header, scrolling, keyboard selection and the resizable side panel shared by both galleries. |
| [GalleryTileView.tsx](GalleryTileView.tsx) | Tile of a classified picture. |
| [PictureGallery.css](PictureGallery.css) | Styles of the picture gallery. |
| [PictureGallery.tsx](PictureGallery.tsx) | Gallery of pictures with their findings, grouped by class or not. |
| [PictureGalleryInspector.tsx](PictureGalleryInspector.tsx) | Detail panel of the selected picture. |
| [pictureSource.ts](pictureSource.ts) | Addresses of the reduced pictures shown in tiles and in the side panel. |
| [PictureTileView.tsx](PictureTileView.tsx) | Tile of a picture with its findings drawn. |
| [ScoreSpectrum.tsx](ScoreSpectrum.tsx) | Ranked class scores of a tile as bars. |
| [useGalleryGrouping.ts](useGalleryGrouping.ts) | Whether the galleries group their pictures by class, remembered across sessions. |
| [useGalleryRows.ts](useGalleryRows.ts) | Rows a gallery shows and the media its tile pictures come from. |
| [useMaskOutlines.ts](useMaskOutlines.ts) | Loads mask outlines of gallery findings. |
