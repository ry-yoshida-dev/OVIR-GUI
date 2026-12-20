import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";
import { ACCESS_TOKEN, SERVER_PORT } from "./e2e/endToEndServer";

const repository = fileURLToPath(new URL("..", import.meta.url));
const isContinuousIntegration = process.env.CI !== undefined;
const origin = `http://127.0.0.1:${SERVER_PORT}`;

export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  // The tests share one server and change its workspace.
  workers: 1,
  forbidOnly: isContinuousIntegration,
  reporter: isContinuousIntegration ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: origin,
    // CI installs Playwright's Chromium; elsewhere the installed Chrome saves downloading a browser.
    ...(isContinuousIntegration ? {} : { channel: "chrome" }),
    viewport: { width: 1600, height: 1000 },
    trace: "retain-on-failure",
  },
  webServer: {
    // The server serves the built interface: run npm run build first.
    command: `uv run --no-sync python tests/end_to_end_server.py --port ${SERVER_PORT} --token ${ACCESS_TOKEN}`,
    cwd: repository,
    env: { PYTHONPATH: `${repository}src` },
    url: `${origin}/?token=${ACCESS_TOKEN}`,
    timeout: 120_000,
    stdout: "pipe",
  },
});
