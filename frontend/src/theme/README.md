# theme

## Overview

App-wide styles. Features and components keep their own styles next to them; the files here hold what they all
build on. Colors are written only in the tokens, and Stylelint rejects them anywhere else.

## Components

| Component | Responsibility |
|---|---|
| [elements.css](elements.css) | Styles of plain elements: page, buttons, fields and labels. |
| [shared.css](shared.css) | Classes used across features: layout helpers, text styles, lists, tables, segmented buttons, progress bars and chart tooltips. |
| [tokens.css](tokens.css) | Theme tokens, the only place where colors are written. The interface has a light theme only. |
