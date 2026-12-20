// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The public home page (site/): its story plays, and fits a phone.
import { bootApp, expect, FONT, test } from "./fixtures.mjs";

test.describe("home page", () => {
  test("every stop plays, one at a time, and stops when pressed again", async ({ page }) => {
    await page.goto("/");
    const buttons = page.locator(".way > button");
    await expect(buttons).toHaveCount(5);
    const playing = () => page.locator("song-player").evaluateAll(
      (players) => players.flatMap((p) => (p.playing ? [p.src] : [])));
    const files = await buttons.evaluateAll((all) => all.map((b) => b.dataset.midi));
    expect(new Set(files).size).toBe(5);
    for (let i = 0; i < 5; i++) {
      await buttons.nth(i).click();
      await expect(buttons.nth(i)).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
      expect(await playing()).toEqual([files[i]]);
      await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(1);
    }
    await buttons.nth(4).click();
    await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(0);
    expect(await playing()).toEqual([]);
  });

  test("pressing another stop while one loads plays only the last", async ({ page }) => {
    await page.goto("/");
    const buttons = page.locator(".way > button");
    for (const i of [1, 2, 3]) await buttons.nth(i).click();
    await expect(buttons.nth(3)).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
    await page.waitForTimeout(1500); // for the others to have loaded too
    await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(1);
    expect(await page.locator("song-player").evaluateAll((players) => players.map((p) => [p.playing, p.src])))
      .toEqual([[true, await buttons.nth(3).getAttribute("data-midi")]]);
  });

  test("nothing is wider than a phone, open or closed", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/");
    await page.locator("details").evaluateAll((all) => all.forEach((d) => { d.open = true; }));
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  });

  test("the sounds load at the first press, and say so if they don't", async ({ page }) => {
    let asked = 0;
    // (A failure is a 203: no error in the console, like a page a hotel's wifi sends instead.)
    await page.context().route(FONT, (route) => (++asked === 1
      ? route.fulfill({ status: 203, body: "not a SoundFont" }) : route.continue()));
    await page.goto("/");
    await page.waitForTimeout(1000);
    expect(asked).toBe(0);
    const first = page.locator(".way > button").first();
    await first.click();
    await expect(page.locator("#sound-problem")).toBeVisible();
    await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(0);
    await first.click(); // what came instead wasn't kept
    await expect(first).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
    await expect(page.locator("#sound-problem")).toBeHidden();
  });

  test("the instrument and ChordBuilder don't download the sounds again", async ({ page }) => {
    let asked = 0;
    await page.context().route(FONT, (route) => { asked += 1; return route.continue(); });
    await page.goto("/");
    const first = page.locator(".way > button").first();
    await first.click();
    await expect(first).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
    await expect.poll(() => page.evaluate(async () => (await (await caches.open("soundfonts")).keys()).length)).toBe(1);
    await page.evaluate(() => localStorage.setItem("mg_seen_welcome", "1"));
    for (const path of ["/app/", "/chordbuilder/"]) {
      await bootApp(page, path);
      await expect.poll(() => page.locator("song-player").first().evaluate(
        (el) => !/loading|didn't/.test(el.querySelector(".say").textContent)), { timeout: 60_000 }).toBe(true);
    }
    expect(asked).toBe(1);
  });
});
