# frontend

## Overview

React + TypeScript user interface built with Vite. `npm run build` type-checks and writes the bundle into
`src/ovir_gui/web/static`, which the Python server serves; `npm run dev` proxies `/api` to the server.

## Components

| Component | Responsibility |
|---|---|
| [src/](src/README.md) | Application source. |
| [e2e/](e2e/README.md) | Browser tests of the built interface against the server. |
| [lint/](lint/README.md) | ESLint and Stylelint toolchain, kept as its own package. |
| [index.html](index.html) | HTML entry of the app. |
| [package.json](package.json) | Dependencies and the `dev`, `build`, `typecheck`, `lint`, `test` and `e2e` scripts. |
| [playwright.config.ts](playwright.config.ts) | Playwright settings: the server the browser tests start and the browser they use. |
| [tsconfig.json](tsconfig.json) | TypeScript settings, including the `@/` alias for `src/`. |
| [vite.config.ts](vite.config.ts) | Vite and Vitest settings: `@/` alias, build output, test files with their environments and `/api` proxy. |

## Examples

```bash
npm install
npm run dev        # http://localhost:5173, proxying /api to OVIR_GUI_BACKEND (default http://127.0.0.1:8000)
npm run typecheck
npm run lint
npm test           # tests next to the source: *.test.ts in Node, *.test.tsx (hooks) in happy-dom
npm run build
npx playwright install chromium   # once; without it the installed Google Chrome is used outside CI
npm run e2e        # browser tests against the server, serving the last build (run from a synced uv environment)
```
