// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// A page opened from another device over plain http has no `caches` (WebKit only
// has it on secure pages), so the SoundFont must still load without it.
import { expect, test } from "./fixtures.mjs";

// A name that isn't localhost and isn't an IP: an insecure origin, as on a phone.
const HOST = "capricorn.test";

test.use({ launchOptions: { args: [`--host-resolver-rules=MAP ${HOST} 127.0.0.1:4173`] } });

test.describe("opened over plain http, from another device", () => {
  test("the SoundFont loads without the cache API, and play is not the fallback", async ({ page }) => {
    await page.goto(`http://${HOST}:4173/app/`);
    const splash = page.locator("#mg-engine-splash");
    await splash.waitFor({ state: "attached", timeout: 30_000 }).catch(() => {});
    await splash.waitFor({ state: "detached", timeout: 150_000 });
    await expect(page.locator("song-player .play").first()).toBeEnabled({ timeout: 120_000 });
    await expect(page.locator("song-player .say").first()).toBeHidden();
  });
});
