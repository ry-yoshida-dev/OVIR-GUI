# components

## Overview

Generic UI primitives shared by features. They know nothing about recognition tasks.

## Components

| Component | Responsibility |
|---|---|
| [Dialog.css](Dialog.css) | Styles of dialogs and their focus ring. |
| [Dialog.tsx](Dialog.tsx) | Modal dialog frame that keeps the keyboard focus inside. |
| [DialogHost.tsx](DialogHost.tsx) | Host for confirmation and message dialogs opened from anywhere. |
| [ErrorLayer.css](ErrorLayer.css) | Styles of field errors and error bubbles. |
| [ErrorLayer.tsx](ErrorLayer.tsx) | Shows the error of an action under the field it was typed in or in a speech bubble at the button or point it started from. |
| [Glyphs.css](Glyphs.css) | Sizes of the icons. |
| [Glyphs.tsx](Glyphs.tsx) | Inline SVG icons. |
| [HistogramBars.css](HistogramBars.css) | Styles of histogram bars. |
| [HistogramBars.tsx](HistogramBars.tsx) | Bars of a histogram, used by score charts and range filters. |
| [InfoTip.css](InfoTip.css) | Styles of the info icon and its explanation. |
| [InfoTip.tsx](InfoTip.tsx) | Info icon that shows an explanation on hover or focus. |
| [Menu.css](Menu.css) | Styles of popup menus. |
| [Menu.tsx](Menu.tsx) | Popup menu, operable by arrow keys, and the hook that opens it. |
| [MixedCheckbox.tsx](MixedCheckbox.tsx) | Checkbox with an indeterminate state for partially checked groups. |
| [NumberField.tsx](NumberField.tsx) | Numeric input that commits validated values. |
| [PicturePicker.css](PicturePicker.css) | Styles of picture pickers and their lists. |
| [PicturePicker.tsx](PicturePicker.tsx) | One-line fields opening a list that pictures each option, choosing one or, with check boxes, several. |
| [PopoverButton.css](PopoverButton.css) | Styles of popovers. |
| [PopoverButton.tsx](PopoverButton.tsx) | Button that opens a popover. |
| [Section.css](Section.css) | Styles of sections, their headers and bodies. |
| [Section.tsx](Section.tsx) | Collapsible titled section. |
| [Splitter.css](Splitter.css) | Styles of pane dividers. |
| [Splitter.tsx](Splitter.tsx) | Divider between panes, moved by dragging or by arrow keys. |
| [TeX.css](TeX.css) | Styles of TeX formulas. |
| [TeX.tsx](TeX.tsx) | Renders a TeX formula with KaTeX; loaded lazily. |
| [TooltipLayer.css](TooltipLayer.css) | Styles of the tooltip. |
| [TooltipLayer.tsx](TooltipLayer.tsx) | Single tooltip layer serving every `title`-like hint, on hover and on reaching a control with the keyboard, following a title that changes meanwhile. |
| [UndoRedoButtons.tsx](UndoRedoButtons.tsx) | Undo and redo buttons of a section header, each saying what it would take back or apply again. |
