// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// What the public site counts (webapp/shared/visits.js), and that nothing else does.
import { bootApp, expect, test } from "./fixtures.mjs";

const PUBLIC = "https://galenspikes.github.io/music-generator";

/** Every count the page sends, none of which leaves this computer. */
async function watchCounts(page) {
  const counts = [];
  await page.context().route("https://capricorn.goatcounter.com/**", (route) => {
    counts.push(Object.fromEntries(new URL(route.request().url()).searchParams));
    expect(route.request().postData()).toBeNull();
    return route.fulfill({ status: 200, body: "" });
  });
  await page.addInitScript(() => {
    localStorage.setItem("mg_seen_welcome", "1");
    Object.defineProperty(navigator, "webdriver", { get: () => false }); // tests aren't counted
  });
  return counts;
}

/** Answer the public site's address with the local builds. */
const servePublicSite = (page, baseURL) =>
  page.context().route(`${PUBLIC}/**`, async (route) => {
    const url = route.request().url().replace(PUBLIC, baseURL);
    await route.fulfill({ response: await route.fetch({ url }) });
  });

async function playSaveAndDownload(page) {
  const player = page.locator("song-player").first();
  const play = player.locator("button.play");
  await expect(play).toBeEnabled({ timeout: 90_000 });
  for (const playing of [true, false, true, false]) {
    await play.click();
    await expect.poll(() => player.evaluate((el) => el.playing)).toBe(playing);
  }
  await page.getByRole("link", { name: "MIDI" }).click();
  await page.locator(".btn-save").click();
  await page.locator(".modal input").first().fill("A private title");
  await page.locator(".modal-actions").getByRole("button", { name: "Save" }).click();
  await expect(page.locator(".modal-actions")).toHaveCount(0);
}

test.describe("counting visits", () => {
  // The routes have to see every request, so no service worker in between.
  test.use({ serviceWorkers: "block" });

  test("the instrument on the public site sends the page and the action, nothing else", async ({ page, baseURL }) => {
    const counts = await watchCounts(page);
    await servePublicSite(page, baseURL);
    await bootApp(page, `${PUBLIC}/app/?a=secret`);
    await playSaveAndDownload(page);
    await expect.poll(() => counts).toEqual([
      { p: "/app/" },
      { p: "played /app/", e: "true" },
      { p: "downloaded /app/", e: "true" },
      { p: "saved /app/", e: "true" },
    ]);
  });

  test("ChordBuilder on the public site counts a visit, playing and saving", async ({ page, baseURL }) => {
    const counts = await watchCounts(page);
    await servePublicSite(page, baseURL);
    await bootApp(page, `${PUBLIC}/chordbuilder/`);
    await page.getByRole("button", { name: "+ Chord" }).click();
    await page.getByRole("button", { name: /Play/ }).first().click();
    await expect.poll(() => counts).toContainEqual({ p: "played /chordbuilder/", e: "true" });
    await page.getByRole("button", { name: /Stop/ }).first().click();
    await page.getByRole("button", { name: /Save/ }).first().click();
    await page.getByRole("textbox").first().fill("A private title");
    await page.getByRole("button", { name: /^save$/i }).last().click();
    await expect.poll(() => counts).toEqual([
      { p: "/chordbuilder/" },
      { p: "played /chordbuilder/", e: "true" },
      { p: "saved /chordbuilder/", e: "true" },
    ]);
  });

  test("a copy anywhere else counts nothing", async ({ page }) => {
    const counts = await watchCounts(page);
    await bootApp(page, "/app/");
    await playSaveAndDownload(page);
    expect(counts).toEqual([]);
  });

  test("you can leave yourself out, and come back", async ({ page, baseURL }) => {
    const counts = await watchCounts(page);
    await servePublicSite(page, baseURL);
    const said = [];
    page.on("dialog", (dialog) => { said.push(dialog.message()); return dialog.accept(); });
    await bootApp(page, `${PUBLIC}/app/#dont-count-me`);
    await bootApp(page, `${PUBLIC}/chordbuilder/`);
    expect(counts).toEqual([]);
    await bootApp(page, `${PUBLIC}/app/#count-me`);
    await expect.poll(() => counts).toEqual([{ p: "/app/" }]);
    expect(said).toEqual([expect.stringContaining("won't be counted"), expect.stringContaining("counted again")]);
  });
});
