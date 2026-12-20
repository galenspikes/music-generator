// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The public home page (site/): its story plays, and fits a phone.
import { expect, test } from "./fixtures.mjs";

test.describe("home page", () => {
  test("every stop plays, one at a time, and stops when pressed again", async ({ page }) => {
    await page.goto("/");
    const buttons = page.locator(".way > button");
    await expect(buttons).toHaveCount(5);
    const playing = () => page.locator(".way midi-player").evaluateAll(
      (players) => players.flatMap((p, i) => (p.playing ? [i] : [])));
    for (let i = 0; i < 5; i++) {
      await buttons.nth(i).click();
      await expect(buttons.nth(i)).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
      expect(await playing()).toEqual([i]);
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
    expect(await page.locator(".way midi-player").evaluateAll(
      (players) => players.map((p) => p.playing))).toEqual([false, false, false, true, false]);
  });

  test("nothing is wider than a phone, open or closed", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/");
    await page.locator("details").evaluateAll((all) => all.forEach((d) => { d.open = true; }));
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  });

  test("sounds that never load are said to be missing", async ({ page }) => {
    await page.clock.install();
    await page.route("**/*.mid", () => {}); // never answered
    await page.goto("/");
    await page.locator(".way > button").first().click();
    await page.clock.runFor(21_000);
    await expect(page.locator("#sound-problem")).toBeVisible();
    await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(0);
  });
});
