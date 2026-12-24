# media

## Overview

Media list, upload and navigation.

## Components

| Component | Responsibility |
|---|---|
| [AddMediaMenu.tsx](AddMediaMenu.tsx) | Menu adding media and deleting the closed uploads and the findings of missing files. |
| [Media.css](Media.css) | Styles of the media list. |
| [MediaFilePickers.tsx](MediaFilePickers.tsx) | Hidden pickers of files and of a folder to upload. |
| [MediaGroupRows.tsx](MediaGroupRows.tsx) | Files of one group of the media list, drawing only those in view. |
| [MediaKindBadges.tsx](MediaKindBadges.tsx) | Badges of accepted media kinds. |
| [MediaKindGlyph.tsx](MediaKindGlyph.tsx) | Icon of a media kind. |
| [MediaList.tsx](MediaList.tsx) | List of opened media. |
| [MediaListRow.tsx](MediaListRow.tsx) | Row of one medium, drawn again only when its content changes. |
| [MediaStatusMark.tsx](MediaStatusMark.tsx) | Status mark of a media entry. |
| [MediaStatusNote.tsx](MediaStatusNote.tsx) | Status note of a media entry. |
| [MediaStepper.tsx](MediaStepper.tsx) | Previous and next media buttons. |
| [useMediaNavigation.ts](useMediaNavigation.ts) | Moves between media in list order. |
| [useMediaUpload.ts](useMediaUpload.ts) | Uploads dropped or chosen media and reports progress. |
