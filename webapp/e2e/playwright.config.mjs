// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { defineConfig, devices } from "@playwright/test";

const port = 4173;

export default defineConfig({
  testDir: "./tests",
  // Booting the engine downloads Pyodide from the CDN: allow for it.
  timeout: 180_000,
  expect: { timeout: 30_000 },
  // CI retries once so the report shows both attempts, but a test that only
  // passes on retry still fails the run: flakiness gets fixed, not hidden.
  retries: process.env.CI ? 1 : 0,
  failOnFlakyTests: !!process.env.CI,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1280, height: 900 },
  },
  // Chromium runs everything. Safari's engine, on the Mac and the iPhone, runs what's
  // tagged @webkit: that it starts, plays and sounds right, at three sizes.
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 },
                               launchOptions: { args: ["--autoplay-policy=no-user-gesture-required"] } } },
    ...Object.entries({
      "webkit-mac": { ...devices["Desktop Safari"], viewport: { width: 1280, height: 900 } },
      "webkit-iphone": devices["iPhone 17 Pro"],
      "webkit-ipad": devices["iPad Pro 11 landscape"],
    }).map(([name, use]) => ({ name, use, grep: /@webkit/ })),
  ],
  webServer: {
    command: `node ../serve.mjs ${port}`,
    url: `http://127.0.0.1:${port}/app/`,
    reuseExistingServer: !process.env.CI,
  },
});
