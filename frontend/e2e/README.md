# e2e

## Overview

Browser tests run by Playwright against the real server, started by [playwright.config.ts](../playwright.config.ts)
from [tests/end_to_end_server.py](../../tests/end_to_end_server.py) with the fake recognizer and two generated images.

## Components

| Component | Responsibility |
|---|---|
| [endToEndServer.ts](endToEndServer.ts) | Port and access token of the server the tests start. |
| [smoke.spec.ts](smoke.spec.ts) | Opens media, adds a class, infers, rejects a finding and exports through the interface. |
