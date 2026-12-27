// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Retakes the docs' pictures from the instrument's build: `make pictures`, after
// `npm run build` in ../frontend. Tutorial 1's go in docs/tutorials/pictures/, the how-to
// guides' in docs/how-to/pictures/, and the pictures a link to the home page or the
// instrument shows on other sites in site/assets/previews/.
import { spawn } from "node:child_process";
import { mkdir } from "node:fs/promises";
import { chromium } from "@playwright/test";
import { CHORD_CARDS, DRUM_GRID, SONG_TAB } from "./guides.mjs";
import { param, STEPS } from "./tutorial-1.mjs";

const PORT = 4174;
const OUT = new URL("../../docs/tutorials/pictures/", import.meta.url).pathname;
const GUIDES = new URL("../../docs/how-to/pictures/", import.meta.url).pathname;
const PREVIEWS = new URL("../../site/assets/previews/", import.meta.url).pathname;
const server = spawn("node", [new URL("../serve.mjs", import.meta.url).pathname, String(PORT)],
                     { stdio: "ignore" });
const module = (page, name) => page.locator(".module", { has: page.locator(".module-name", { hasText: name }) });
// A change makes a new take a moment later: wait until the player has it.
const src = (page) => page.locator("song-player").first().evaluate((el) => el.src);
// A picture of a settled screen: the pointer out of the way and no fade or hover half
// done, so a retake changes only what changed. Of a part of the page, or of the whole
// window; with no path it only gives the picture back.
async function picture(target, path) {
  await (target.page?.() ?? target).mouse.move(0, 0);
  return target.screenshot({ path, animations: "disabled" });
}
// The take is in: the player has it and the engine is idle.
async function takeIsIn(page) {
  await page.waitForFunction(() => document.querySelector("song-player")?.src);
  await page.locator(".statustext").getByText("ready").waitFor();
}
async function step(page, s) {
  const before = await src(page);
  await s.do(page);
  await page.waitForFunction((old) => document.querySelector("song-player").src !== old, before);
  await page.locator(".statustext").getByText("ready").waitFor();
}

try {
  await mkdir(OUT, { recursive: true });
  await mkdir(GUIDES, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  for (let i = 0; i < 40; i++) {
    try { await page.goto(`http://127.0.0.1:${PORT}/app/`); break; } catch { await page.waitForTimeout(250); }
  }
  const shot = (locator, name) => picture(locator, `${OUT}leave-home-${name}.png`);
  const [home, chords, drums, interrupters, voices] = STEPS;

  await page.locator(".pad").first().waitFor({ timeout: 150_000 });
  await takeIsIn(page);
  await shot(page.locator(".deck"), "1-start");
  await step(page, home);
  await shot(module(page, "Time"), "2-time");
  await step(page, chords);
  await shot(param(page, "keys"), "3-chords");
  await step(page, drums);
  await param(page, "perc_main").getByRole("button", { name: "grid", exact: true }).click();
  await shot(param(page, "perc_main"), "4-drums");
  await step(page, interrupters);
  await step(page, voices);
  await page.locator(".tabbar .tab", { hasText: "Listen" }).click();
  await shot(page.locator(".player-wrap"), "5-player");

  // The guides' pictures, each from home, on a first visit, once its take is in: the
  // take says which controls can't change it, and those are greyed out.
  const fromHome = async () => {
    const fresh = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    await fresh.goto(`http://127.0.0.1:${PORT}/app/`);
    await fresh.locator(".pad").first().waitFor({ timeout: 150_000 });
    await takeIsIn(fresh);
    return fresh;
  };
  for (const [recipe, name] of [[CHORD_CARDS, "chord-cards"], [DRUM_GRID, "drum-grid"]]) {
    const fresh = await fromHome();
    await recipe.do(fresh);
    await fresh.waitForTimeout(500); // the strip of what plays comes from the engine
    await picture(param(fresh, recipe.field), `${GUIDES}${name}.png`);
  }
  const voicing = await fromHome();
  await voicing.locator(".tabbar .tab", { hasText: "Editor" }).click();
  await picture(module(voicing, "Voices"), `${GUIDES}voicing.png`);
  const song = await fromHome();
  await SONG_TAB.do(song);
  await picture(song.locator(".song-editor"), `${GUIDES}song-tab.png`);

  // The previews, 1200 by 630. The home page's is its top.
  const site = await browser.newPage({ viewport: { width: 1200, height: 630 } });
  await site.goto(`http://127.0.0.1:${PORT}/`);
  await site.evaluate(() => document.fonts.ready);
  await picture(site, `${PREVIEWS}home.png`);
  // The instrument's is its name over the drum grid with the guide's groove: the Drums
  // module at its widest, taken at twice the pixels so it stays sharp drawn larger.
  const wide = await browser.newPage({ viewport: { width: 2000, height: 1000 }, deviceScaleFactor: 2 });
  await wide.goto(`http://127.0.0.1:${PORT}/app/`);
  await wide.locator(".pad").first().waitFor({ timeout: 150_000 });
  await takeIsIn(wide);
  await DRUM_GRID.do(wide);
  await wide.waitForTimeout(500);
  const grid = await picture(module(wide, /^Drums$/).first());
  await site.setContent(`<!DOCTYPE html><link rel="stylesheet" href="http://127.0.0.1:${PORT}/theme.css">
<style>
  body { margin: 0; height: 630px; overflow: hidden; font-family: var(--sans);
         background: linear-gradient(180deg, var(--rack2), var(--rack)); }
  h1 { position: absolute; left: 60px; top: 38px; margin: 0; font-size: 80px; color: var(--amber); }
  p { position: absolute; left: 60px; top: 140px; margin: 0; font-size: 32px; color: var(--ink); }
  img { position: absolute; left: 60px; top: 214px; width: 1080px; border-radius: 8px;
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.6); }
</style>
<h1>Capricorn</h1><p>Chords, bass, drums and melody, out as MIDI</p>
<img src="data:image/png;base64,${grid.toString("base64")}">`);
  await site.evaluate(() => document.fonts.ready);
  await picture(site, `${PREVIEWS}app.png`);
  await browser.close();
} finally {
  server.kill();
}
