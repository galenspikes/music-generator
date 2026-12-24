// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Retakes the pictures in tutorial 1 from the instrument's build: `make pictures`, after
// `npm run build` in ../frontend. They go in docs/tutorials/pictures/.
import { spawn } from "node:child_process";
import { mkdir } from "node:fs/promises";
import { chromium } from "@playwright/test";
import { param, STEPS } from "./tutorial-1.mjs";

const PORT = 4174;
const OUT = new URL("../../docs/tutorials/pictures/", import.meta.url).pathname;
const server = spawn("node", [new URL("../serve.mjs", import.meta.url).pathname, String(PORT)],
                     { stdio: "ignore" });
const panel = (page, name) => page.locator(".panel", { has: page.locator(".panel-name", { hasText: name }) });
// A change makes a new take a moment later: wait until the player has it.
const src = (page) => page.locator("song-player").first().evaluate((el) => el.src);
async function step(page, s) {
  const before = await src(page);
  await s.do(page);
  await page.waitForFunction((old) => document.querySelector("song-player").src !== old, before);
  await page.locator(".statustext").getByText("ready").waitFor();
}

try {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  for (let i = 0; i < 40; i++) {
    try { await page.goto(`http://127.0.0.1:${PORT}/app/`); break; } catch { await page.waitForTimeout(250); }
  }
  const shot = (locator, name) => locator.screenshot({ path: `${OUT}leave-home-${name}.png` });
  const [home, chords, drums, interrupters, voices] = STEPS;

  await page.getByRole("button", { name: /Start at home/ }).waitFor({ timeout: 150_000 });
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
  await browser.close();
} finally {
  server.kill();
}
