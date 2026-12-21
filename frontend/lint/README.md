# lint

## Overview

ESLint and Stylelint toolchain for the frontend, installed by the frontend's `postinstall`. It is a separate package
because typescript-eslint requires the TypeScript 6 API while the build uses TypeScript 7.

## Components

| Component | Responsibility |
|---|---|
| [eslint.config.js](eslint.config.js) | Lint rules for `src/` and `vite.config.ts`, read with the type information of the frontend's `tsconfig.json`. |
| [package.json](package.json) | ESLint, Stylelint and their plugins. |
| [stylelint.config.js](stylelint.config.js) | Style rules for the CSS in `src/`: colors only in `src/theme/tokens.css`, and no dark theme. |
