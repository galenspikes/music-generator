// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Tutorial 1 makes the home page's music: each of its steps, done in the instrument as a
// reader does it (../tutorial-1.mjs), gives the take the home page plays for that stop.
import { readFile } from "node:fs/promises";
import { readMidi } from "../../shared/sound/midi.js";
import { STEPS } from "../tutorial-1.mjs";
import { bootApp, expect, test } from "./fixtures.mjs";

/** Where the take on the player first differs from the home page's stop, or "same". */
async function differs(page, stop) {
  const file = await readFile(new URL(`../../../site/assets/midi/${stop}.mid`, import.meta.url));
  const want = readMidi(file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength)).notes;
  const last = Math.max(...want.map((n) => n.start));
  // The tutorial's takes are 32 s, the longest stop: compare the stop's length of it.
  const got = (await page.locator("song-player").first().evaluate((el) => el.notes))
    .filter((n) => n.start <= last + 1e-6);
  const key = (n) => `${n.channel}:${n.pitch}@${n.start.toFixed(3)}-${n.end.toFixed(3)}`;
  const [a, b] = [want.map(key).sort(), got.map(key).sort()];
  const i = a.findIndex((k, j) => k !== b[j]);
  return a.length === b.length && i < 0 ? "same" : `${a.length} vs ${b.length} notes; first: ${a[i]} vs ${b[i]}`;
}

test("tutorial 1 makes the home page's music, stop by stop", async ({ page }) => {
  await bootApp(page, "/app/");
  for (const step of STEPS) {
    await step.do(page);
    await expect.poll(() => differs(page, step.stop), { message: step.stop }).toBe("same");
  }
});

test("the tutorial's pictures show in the Docs tab too", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("mg_seen_welcome", "1"));
  await bootApp(page, "/app/");
  await page.locator(".tabbar .tab", { hasText: "Docs" }).click();
  await page.getByText("In the instrument 1 — Leave home", { exact: true }).click();
  const pictures = page.locator(".doc-md img");
  await expect(pictures).toHaveCount(5);
  await expect.poll(() => pictures.evaluateAll(
    (all) => all.filter((img) => img.complete && img.naturalWidth > 0).length)).toBe(5);
});
