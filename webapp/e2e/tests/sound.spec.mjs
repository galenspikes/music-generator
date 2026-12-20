// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// What the instrument plays, measured on the audio itself (.claude/rules/one-sound.md).
import { readFile } from "node:fs/promises";
import { bootApp, bootWith, expect, openFromLibrary, test } from "./fixtures.mjs";

const RATE = 44100;
const DEFAULT_FONT = new URL("../../frontend/dist-browser/sound/MuseScore_General.sf3", import.meta.url);

/** The WAV the instrument gives: { left, right }, samples from -1 to 1. */
async function heard(page) {
  await expect(page.locator("song-player .play").first()).toBeEnabled({ timeout: 90_000 });
  const downloading = page.waitForEvent("download");
  await page.getByRole("button", { name: /WAV/ }).click();
  const file = await readFile(await (await downloading).path());
  expect(file.toString("latin1", 0, 4)).toBe("RIFF");
  const side = (at) => Float32Array.from({ length: (file.length - 44) / 4 },
    (_, i) => file.readInt16LE(44 + i * 4 + at) / 32768);
  return { left: side(0), right: side(2) };
}

/** Level in dB from one second to another. */
const level = (samples, from, to) => {
  const part = samples.subarray(from * RATE, to * RATE);
  return 20 * Math.log10(Math.sqrt(part.reduce((sum, x) => sum + x * x, 0) / part.length) + 1e-9);
};

const song = (settings, keys = "C::maj7") => ({ title: "Sound", tempo: 60,
  defaults: { instrument: "violin", chord_length: "w", satb: "block" },
  sections: [{ name: "A", keys, bars: 2, ...settings }] });

test.describe("what it plays", () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("mg_seen_welcome", "1"));
  });

  test("volume and pan are heard, and held notes last", async ({ page }) => {
    const only = (vol, pan) => ({ soprano: { vol, pan }, alto: { vol, pan }, tenor: { vol, pan }, bass: { vol, pan } });
    await bootWith(page, { songs: {
      loud: { ...song({ mix: only(120, 64) }), title: "Loud" },
      quiet: { ...song({ mix: only(60, 64) }), title: "Quiet" },
      left: { ...song({ mix: only(100, 10) }), title: "Left" },
    } });
    const src = () => page.locator("song-player").first().evaluate((el) => el.src);
    const open = async (title) => {
      await expect.poll(src).not.toBe("");
      const before = await src();
      await openFromLibrary(page, title);
      await expect.poll(src).not.toBe(before);
      return heard(page);
    };

    const loud = await open("Loud");
    // A whole note at 60 bpm is four seconds, and strings hold it to the end.
    expect(Math.abs(level(loud.left, 3.2, 3.8) - level(loud.left, 1, 2))).toBeLessThan(4);
    const quiet = await open("Quiet");
    expect(level(loud.left, 1, 3) - level(quiet.left, 1, 3)).toBeGreaterThan(9);
    const left = await open("Left");
    expect(level(left.left, 1, 3) - level(left.right, 1, 3)).toBeGreaterThan(6);
  });

  test("a take played again sounds the same", async ({ page }) => {
    await bootApp(page, "/app/");
    const first = await heard(page);
    await page.evaluate(() => { const p = document.querySelector("song-player"); p.src = `${p.src}`; });
    const again = await heard(page);
    expect(again.left.length).toBe(first.left.length);
    expect(again.left.reduce((most, x, i) => Math.max(most, Math.abs(x - first.left[i])), 0)).toBeLessThan(0.001);
  });

  test("a SoundFont from your computer plays, stays, and can be removed", async ({ page }) => {
    await bootApp(page, "/app/");
    const picker = page.getByTitle("SoundFont: the sounds it plays with");
    const say = page.locator("song-player .say").first();
    await expect(page.locator("song-player .play").first()).toBeEnabled({ timeout: 90_000 });
    await page.getByLabel("SoundFont file").setInputFiles({
      name: "Mine.sf3", mimeType: "", buffer: await readFile(DEFAULT_FONT) });
    await expect(picker).toHaveValue("opened:Mine.sf3");
    await expect(say).toBeHidden();
    await expect(page.locator("song-player .play").first()).toBeEnabled();

    await bootApp(page, "/app/");
    await expect(picker).toHaveValue("opened:Mine.sf3");
    await expect(page.locator("song-player .play").first()).toBeEnabled({ timeout: 90_000 });
    await page.getByRole("button", { name: "remove Mine" }).click();
    await expect(picker).toHaveValue("default");
    await expect(picker.locator("option", { hasText: "Mine" })).toHaveCount(0);
  });

  test("a file that isn't a SoundFont says so, and the next one works", async ({ page }) => {
    await bootApp(page, "/app/");
    const player = page.locator("song-player").first();
    await expect(player.locator(".play")).toBeEnabled({ timeout: 90_000 });
    await page.getByLabel("SoundFont file").setInputFiles({
      name: "Not one.sf2", mimeType: "", buffer: Buffer.from("not a SoundFont") });
    await expect(player.locator(".say")).toContainText("didn't load");
    await page.getByTitle("SoundFont: the sounds it plays with").selectOption("default");
    await expect(player.locator(".say")).toBeHidden({ timeout: 90_000 });
    await expect(player.locator(".play")).toBeEnabled();
  });
});
