# classes

## Overview

Class list editing and the dialogs around it.

## Components

| Component | Responsibility |
|---|---|
| [ClassEditor.tsx](ClassEditor.tsx) | Tree editor of classes and their prompts: text, reference images and drawings on pictures. |
| [Classes.css](Classes.css) | Styles of the class list, class sets and class dialogs. |
| [ClassSetDialog.tsx](ClassSetDialog.tsx) | Saves and loads class sets. |
| [ClassTextDialog.tsx](ClassTextDialog.tsx) | Edits the class list as text. |
| [LabelModePicture.tsx](LabelModePicture.tsx) | Picture of a label mode: which of three class scores become the label. |
| [LabelModePicker.tsx](LabelModePicker.tsx) | Field choosing whether a classified picture gets its best class or every class reaching its minimum, pictured on class scores. |
| [ReferenceDialog.tsx](ReferenceDialog.tsx) | Adds reference images with boxes to a class. |
| [useClassSetLoader.ts](useClassSetLoader.ts) | Loads a class set, asking first when that discards unsaved classes or drawings. |
| [useClassTreeDrag.ts](useClassTreeDrag.ts) | Moves prompts and reference images between classes by dragging their rows. |
| [class-tree/](class-tree/README.md) | Rows and model of the class tree. |
