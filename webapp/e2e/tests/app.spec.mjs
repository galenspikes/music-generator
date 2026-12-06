// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The web instrument (/app/), running its engine in the browser.
import { bootApp, expect, test } from "./fixtures.mjs";

const status = (page) => page.locator(".statustext");
const player = (page) => page.locator("midi-player").first();

/** Notes loaded into the main player (0 until a song is in). */
const playerNotes = (page) =>
  player(page).evaluate((el) => el.noteSequence?.notes?.length ?? 0);

test.describe("web instrument", () => {
  test.beforeEach(async ({ page }) => {
    // Skip the first-visit welcome except in the test that checks it.
    await page.addInitScript(() => localStorage.setItem("mg_seen_welcome", "1"));
  });

  test("boots the engine and loads the opening song into the player", async ({ page }) => {
    await bootApp(page, "/app/");
    await expect(status(page)).toHaveText("ready");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(100);
    await expect(page.locator("midi-visualizer svg").first()).toBeVisible();
    // The /api calls were answered in the page: nothing hit the network.
    const apiRequests = [];
    page.on("request", (r) => { if (new URL(r.url()).pathname.startsWith("/api/")) apiRequests.push(r.url()); });
    await page.getByRole("button", { name: /new take/i }).click();
    await expect(status(page)).toHaveText("ready");
    expect(apiRequests).toEqual([]);
  });

  test("a new take regenerates, and the player plays it", async ({ page }) => {
    await bootApp(page, "/app/");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    const before = await player(page).evaluate((el) => el.src);
    await page.getByRole("button", { name: /new take/i }).click();
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(before);
    await expect(status(page)).toHaveText("ready");

    // Play the way a listener does: the player's own button, which stays
    // disabled until the new take's notes and soundfont samples are loaded
    // (on a cold cache the samples take a while).
    const play = player(page).locator("button.play");
    await expect(play).toBeEnabled({ timeout: 90_000 });
    await play.click();
    await expect.poll(() => player(page).evaluate((el) => el.currentTime))
      .toBeGreaterThan(0.5);
    await play.click(); // stop
    await expect.poll(() => player(page).evaluate((el) => el.playing)).toBe(false);
  });

  test("every tab renders its content", async ({ page }) => {
    await bootApp(page, "/app/");
    const tab = (name) => page.locator(".tabbar .tab", { hasText: name });

    await tab("Library").click();
    await expect(page.getByPlaceholder("filter songs & presets…")).toBeVisible();
    await expect(page.locator(".lib-row", { hasText: "Autumn Leaves" })).toBeVisible();

    await tab("Song").click();
    await expect(page.getByRole("button", { name: /Generate & Play/ })).toBeVisible();

    await tab("Editor").click();
    await expect(page.getByText("Harmony", { exact: true }).first()).toBeVisible();

    await tab("Docs").click();
    await expect(page.getByPlaceholder("search recipes…")).toBeVisible();
    await page.locator(".docs-navitem", { hasText: "Tutorial 1" }).click();
    await expect(page.locator(".docs-body h1").first()).toContainText(/groove/i);

    await tab("Listen").click();
    await expect(player(page)).toBeVisible();
  });

  test("loading a song from the library generates it", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.locator(".tabbar .tab", { hasText: "Library" }).click();
    await page.locator(".lib-row", { hasText: "Autumn Leaves" }).click();
    await expect(page.locator(".song-current")).toContainText("Autumn Leaves");
    await expect(status(page)).toHaveText("ready");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
  });

  test("a saved preset persists on this device across a reload", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: "Save", exact: true }).first().click();
    await page.getByPlaceholder("My Cool Groove").fill("E2E Groove");
    await page.locator(".modal-actions").getByRole("button", { name: "Save" }).click();
    await expect(page.locator(".modal-actions")).toHaveCount(0);

    await bootApp(page, "/app/");
    await page.locator(".tabbar .tab", { hasText: "Library" }).click();
    await expect(page.locator(".lib-row", { hasText: "E2E Groove" })).toBeVisible();
  });
});

test("the first visit shows the welcome, once", async ({ page }) => {
  await bootApp(page, "/app/");
  const welcome = page.getByRole("heading", { name: /Welcome to the Music Generator/ });
  await expect(welcome).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(welcome).toHaveCount(0);
  // Escape counts as seeing it (not only the 8 s auto-dismiss).
  expect(await page.evaluate(() => localStorage.getItem("mg_seen_welcome"))).toBe("1");
  await bootApp(page, "/app/");
  await expect(page.locator(".tabbar")).toBeVisible();
  await expect(welcome).toHaveCount(0);
});
