// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Retakes the docs' pictures from the instrument's build: `make pictures`, after
// `npm run build` in ../frontend. Tutorial 1's go in docs/tutorials/pictures/, the how-to
// guides' in docs/how-to/pictures/.
import { spawn } from "node:child_process";
import { mkdir } from "node:fs/promises";
import { chromium } from "@playwright/test";
import { CHORD_CARDS, DRUM_GRID, SONG_TAB } from "./guides.mjs";
import { param, STEPS } from "./tutorial-1.mjs";

const PORT = 4174;
const OUT = new URL("../../docs/tutorials/pictures/", import.meta.url).pathname;
const GUIDES = new URL("../../docs/how-to/pictures/", import.meta.url).pathname;
const server = spawn("node", [new URL("../serve.mjs", import.meta.url).pathname, String(PORT)],
                     { stdio: "ignore" });
const panel = (page, name) => page.locator(".panel", { has: page.locator(".panel-name", { hasText: name }) });
// A change makes a new take a moment later: wait until the player has it.
const src = (page) => page.locator("song-player").first().evaluate((el) => el.src);
// A picture of a settled screen: the pointer out of the way and no fade or hover half
// done, so a retake changes only what changed.
async function picture(locator, path) {
  await locator.page().mouse.move(0, 0);
  await locator.screenshot({ path, animations: "disabled" });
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

  await page.getByRole("button", { name: /Start at home/ }).waitFor({ timeout: 150_000 });
  await takeIsIn(page); // the first take is made behind the welcome, which shows at its corners
  await shot(page.locator(".modal"), "1-welcome");
  await step(page, home);
  await shot(panel(page, "Engine"), "2-engine");
  await step(page, chords);
  await shot(param(page, "keys"), "3-chords");
  await step(page, drums);
  await param(page, "perc main").getByRole("button", { name: "grid", exact: true }).click();
  await shot(param(page, "perc main"), "4-drums");
  await step(page, interrupters);
  await step(page, voices);
  await page.locator(".tabbar .tab", { hasText: "Listen" }).click();
  await shot(page.locator(".deck"), "5-player");

  // The guides' pictures, each from home, on a first visit, once its take is in: the
  // take says which controls can't change it, and those are greyed out.
  const fromHome = async () => {
    const fresh = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    await fresh.goto(`http://127.0.0.1:${PORT}/app/`);
    await fresh.getByRole("button", { name: /Start at home/ }).click({ timeout: 150_000 });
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
  await picture(panel(voicing, "Voicing"), `${GUIDES}voicing.png`);
  const song = await fromHome();
  await SONG_TAB.do(song);
  await picture(song.locator(".song-editor"), `${GUIDES}song-tab.png`);
  await browser.close();
} finally {
  server.kill();
}
