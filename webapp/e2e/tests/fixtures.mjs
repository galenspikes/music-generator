// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Shared setup: every test fails on an uncaught page error or a console
// error, and `bootApp` waits for the in-browser engine to come up.
import { test as base, expect } from "@playwright/test";

export const test = base.extend({
  page: async ({ page }, use) => {
    const problems = [];
    page.on("pageerror", (err) => problems.push(`page error: ${err.message}`));
    page.on("console", (msg) => {
      if (msg.type() === "error") problems.push(`console error: ${msg.text()}`);
    });
    await use(page);
    expect(problems, "the page logged errors").toEqual([]);
  },
});

export { expect };

/** Open an app and wait for the engine splash to appear and go away. */
export async function bootApp(page, path) {
  await page.goto(path);
  const splash = page.locator("#mg-engine-splash");
  await splash.waitFor({ state: "attached", timeout: 30_000 }).catch(() => {});
  await splash.waitFor({ state: "detached", timeout: 150_000 });
}
