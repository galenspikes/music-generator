// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// What the instrument plays, measured on the audio itself: it sounds the same everywhere.
import { execFile } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { bootApp, bootWith, expect, openFromLibrary, test } from "./fixtures.mjs";

const RATE = 44100;
const REPO = fileURLToPath(new URL("../../../", import.meta.url));
const DEFAULT_FONT = new URL("../../frontend/dist/sound/MuseScore_General.sf3", import.meta.url);

/** The WAV the instrument gives: { left, right }, samples from -1 to 1. */
async function heard(page) {
  await expect(page.locator("song-player .play").first()).toBeEnabled({ timeout: 90_000 });
  const downloading = page.waitForEvent("download");
  await page.getByRole("button", { name: /WAV/ }).click();
  return samples(await readFile(await (await downloading).path()));
}

/** A WAV file's samples from -1 to 1: { left, right }. */
function samples(file) {
  const at = file.indexOf("data") + 8;
  const side = (n) => Float32Array.from({ length: Math.floor((file.length - at) / 4) },
    (_, i) => file.readInt16LE(at + i * 4 + n) / 32768);
  return { left: side(0), right: side(2) };
}

/** Level in dB from one second to another. */
const level = (side, from, to) => {
  const part = side.subarray(from * RATE, to * RATE);
  return 20 * Math.log10(Math.sqrt(part.reduce((sum, x) => sum + x * x, 0) / part.length) + 1e-9);
};

const song = (settings, keys = "C::maj7") => ({ title: "Sound", tempo: 60,
  defaults: { instrument: "violin", chord_length: "w", satb: "block" },
  sections: [{ name: "A", keys, beats: 8, ...settings }] });

test.describe("what it plays", { tag: "@webkit" }, () => {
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

  test("a render sounds like what the instrument plays", async ({ page }) => {
    // Each part alone, in its own place, then all of them; then a lead on its own
    // channel; then all four dry, with reverb, and with chorus. An organ, because
    // FluidSynth once played its samples 6 dB too loud in the browser only.
    const voices = { soprano: 16, alto: 4, tenor: 42, bass: 32 };
    const places = { soprano: 20, alto: 100, tenor: 50, bass: 80 };
    const mix = (heard) => Object.fromEntries(Object.entries(places).map(([part, pan]) =>
      [part, { vol: heard.includes(part) ? 100 : 0, pan }]));
    const section = (name, heard, drums) => ({ name, keys: "C::maj7, F::maj7", beats: 8,
      mix: mix(heard), ...(drums && { perc: { main: "qb, eg, qc, eg" } }) });
    const all = Object.keys(voices);
    // All four in the middle, so that dry, left and right are the same. A send stays
    // until a section sets it again, so each of these states both.
    const sends = (name, reverb, chorus) => ({ ...section(name, all), mix: Object.fromEntries(
      Object.entries(mix(all)).map(([part, fx]) => [part, { ...fx, pan: 64, reverb, chorus }])) });
    const doc = { title: "Every part", tempo: 120,
      defaults: { voices, chord_length: "h", satb: "block" },
      sections: [...all.map((part) => section(part, [part])), section("drums", [], true),
                 section("together", all, true),
                 { ...section("lead", []), mix: { ...mix([]), lead: { vol: 100, pan: 40 } },
                   lead: { instrument: "flute", motif: "q1 e2 e3 h5", rests: 0 } },
                 sends("dry", 0, 0), sends("reverb", 127, 0), sends("chorus", 0, 127),
                 // One chord held through the section, its volume and reverb on a path:
                 // they move under the held notes.
                 { ...sends("swell", "60:0", 0), keys: "C::maj7", chord_length: 8,
                   mix: Object.fromEntries(all.map((part) =>
                     [part, { vol: "30:120", pan: 64, reverb: "60:0", chorus: 0 }])) },
                 // A piano chord struck for a quarter note, then three beats' rest, under
                 // the sustain pedal: it rings on through the rest.
                 { ...sends("pedal", 0, 0), keys: "C::maj7", pedal: "held",
                   voices: { soprano: 0, alto: 0, tenor: 0, bass: 0 },
                   chord_interrupters: ["qc,hr,qr"], chord_fill_rate: 1 },
                 { ...section("layers", []), mix: { ...mix([]), lead: { vol: 0 } } }] };
    // Two layers, heard in the last section alone: a vibraphone on a channel of its
    // own, placed left, and a drum layer on the drum channel.
    const quiet = { beats: 8 * (doc.sections.length - 1) };
    doc.layers = [
      { name: "bells", instrument: "vibraphone", mix: { vol: 110, pan: 30 },
        steps: [quiet, { beats: 8, melody: "q1 e3 e5 q2 q5 h3 q1 q7" }] },
      { name: "hand drum", steps: [quiet, { beats: 8, perc: { main: "eb, ew, er, ew" } }] }];
    await bootWith(page, { songs: { every: doc } });
    const src = () => page.locator("song-player").first().evaluate((el) => el.src);
    await expect.poll(src).not.toBe("");
    const before = await src();
    await openFromLibrary(page, "Every part");
    await expect.poll(src).not.toBe(before);
    const played = await heard(page);

    const folder = test.info().outputPath("render");
    await mkdir(folder, { recursive: true });
    await writeFile(`${folder}/every.yml`, JSON.stringify(doc)); // JSON is YAML
    const python = existsSync(`${REPO}venv/bin/python`) ? `${REPO}venv/bin/python` : "python3";
    // A folder of its own: the same test runs in several browsers at once.
    const out = `_e2e_every_${test.info().project.name}_${test.info().repeatEachIndex}`;
    const { stdout } = await promisify(execFile)(python, ["music_generator.py", "--song", `${folder}/every.yml`,
      "--seed", "42", "--wav", "--out", out], { cwd: REPO });
    const wav = stdout.match(/^Wrote (.+\.wav)$/m)[1];
    const rendered = samples(await readFile(wav));
    // A WAV is normalized: one volume change for the whole piece, which it reports.
    // Taken back out, the render is as loud as the instrument, moment by moment.
    const gain = Number(stdout.match(/^Normalized to .+ LUFS \(([-+][\d.]+) dB\)$/m)[1]);
    for (const kind of ["audio", "midi"]) await rm(`${REPO}output/${kind}/${out}`, { recursive: true });

    // Quarter by quarter of a second: how loud, on which side, and for how long.
    const length = 2 * 2 * doc.sections.length;
    const apart = [];
    for (const side of ["left", "right"]) {
      for (let at = 0; at < length; at += 0.25) {
        const [here, there] = [[played, 0], [rendered, gain]].map(
          ([take, db]) => Math.max(level(take[side], at, at + 0.25) - db, -60));
        if (Math.abs(here - there) > 1) {
          apart.push(`${doc.sections[Math.floor(at / 4)].name} ${side} ${at}s: ${here.toFixed(1)} / ${there.toFixed(1)} dB`);
        }
      }
    }
    expect(apart, "played / rendered").toEqual([]);
    for (let at = 0; at < length; at += 4) expect(level(played.left, at, at + 4)).toBeGreaterThan(-50);
    // ... and the sends are heard: reverb and chorus spread the middle out to the sides.
    const at = (name) => 4 * doc.sections.findIndex((s) => s.name === name);
    const sides = (name) => { // the left-minus-right against the left-plus-right, in dB
      const from = Math.round((at(name) + 1) * RATE);
      let side = 0, mid = 0;
      for (let i = from; i < from + 3 * RATE; i++) {
        side += (played.left[i] - played.right[i]) ** 2; mid += (played.left[i] + played.right[i]) ** 2;
      }
      return 10 * Math.log10(side / mid);
    };
    // Measured: dry -19 dB (the organ's own samples), reverb -14, chorus -8.
    expect(sides("reverb") - sides("dry")).toBeGreaterThan(3);
    expect(sides("chorus") - sides("dry")).toBeGreaterThan(3);
    // ... and a send on a path moves under a held chord, in both.
    for (const [take, db] of [[played, 0], [rendered, gain]]) {
      const swell = (from) => level(take.left, at("swell") + from, at("swell") + from + 0.5) - db;
      expect(swell(3.4) - swell(0.2), "the held chord swells").toBeGreaterThan(6);
      // The chord's notes end half a second in; the pedal holds them on to the next
      // stroke at two seconds, in both (and the quarters above match how long).
      // Measured: the piano dies away 16 dB by then held, and 57 dB without the pedal.
      const pedal = (from, to) => level(take.left, at("pedal") + from, at("pedal") + to) - db;
      expect(pedal(1.5, 2) - pedal(0, 0.5), "the pedal holds it").toBeGreaterThan(-30);
    }
  });

  test("a take played again sounds the same", async ({ page }) => {
    await bootApp(page, "/app/");
    const first = await heard(page);
    await page.evaluate(() => { const p = document.querySelector("song-player"); p.src = `${p.src}`; });
    const again = await heard(page);
    expect(again.left.length).toBe(first.left.length);
    expect(again.left.reduce((most, x, i) => Math.max(most, Math.abs(x - first.left[i])), 0)).toBeLessThan(0.001);
  });

  test("a SoundFont from your computer plays, stays, and can be removed", async ({ page, browserName }) => {
    // Playwright's WebKit runs each test in a private session, which can't store a file
    // (the instrument says so). With a profile on disk it stores it, as Safari does.
    test.skip(browserName === "webkit", "no files in a private session's IndexedDB");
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

  test("a take that can't play says what to do, not the error", async ({ page }) => {
    await bootApp(page, "/app/");
    const player = page.locator("song-player").first();
    await expect(player.locator(".play")).toBeEnabled({ timeout: 90_000 });
    await player.evaluate((el) => {
      window.fetch = () => Promise.reject(new TypeError("Failed to fetch")); // as when offline
      el.src = "take.mid";
    });
    await expect(player.locator(".say")).toHaveText("This take didn't play. Reload the page, then play it again.");
    await expect(player.locator(".say")).toHaveAttribute("title", /fetch/i);
  });

  test("a file that isn't MIDI says so, and doesn't play silence", async ({ page }) => {
    await bootApp(page, "/app/");
    const player = page.locator("song-player").first();
    await expect(player.locator(".play")).toBeEnabled({ timeout: 90_000 });
    for (const how of ["src", "load"]) {
      await player.evaluate((el, how) => {
        const text = new TextEncoder().encode("<!DOCTYPE html><title>Not a take</title>");
        if (how === "src") el.src = URL.createObjectURL(new Blob([text]));
        else el.load(text.buffer);
      }, how);
      await expect(player.locator(".say"), how).toHaveText("This take didn't play. Reload the page, then play it again.");
      await expect(player.locator(".say"), how).toHaveAttribute("title", "this isn't a MIDI file");
      await expect(player.locator(".play"), how).toBeDisabled();
    }
  });

  // Its MIDI is about 87 KB, past the 64 KB the synth's stack holds.
  test("a ten-minute take plays to the end, and so does the next", async ({ page }) => {
    await bootApp(page, "/app/");
    const player = page.locator("song-player").first();
    for (const seconds of [600, 30]) {
      await page.locator(".song-actions input[type=file]").setInputFiles({
        name: `${seconds}.json`, mimeType: "application/json",
        buffer: Buffer.from(JSON.stringify({ name: `${seconds} s`, controls: { keys: "C::maj7, A::min9", seconds } })) });
      await expect(player).toContainText(seconds === 600 ? "10:00" : "0:30", { timeout: 60_000 });
      await expect(player.locator(".play")).toBeEnabled({ timeout: 60_000 });
      const downloading = page.waitForEvent("download", { timeout: 60_000 });
      await page.getByRole("button", { name: /WAV/ }).click();
      const frames = ((await readFile(await (await downloading).path())).length - 44) / 4;
      expect(frames / RATE, player.locator(".say")).toBeGreaterThanOrEqual(seconds);
    }
    await expect(player.locator(".say")).toBeHidden();
  });

  test("once a take is all made, the line saying how far it's made goes, stopped or not", async ({ page }) => {
    await bootApp(page, "/app/");
    const player = page.locator("song-player").first();
    const rendered = player.evaluate((el) => new Promise((done) => el.addEventListener("rendered", done, { once: true })));
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "60.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "60 s", controls: { keys: "C::maj7, A::min9", seconds: 60 } })) });
    await rendered;
    expect(await player.evaluate((el) => el.playing)).toBe(false);
    await expect(player.locator(".track")).not.toHaveClass(/\bmaking\b/);
  });

  // The live page starts each take where the one before it ends, often well ahead.
  test("a take started for later on the audio clock plays then", async ({ page }) => {
    await page.addInitScript(() => {
      window.starts = []; // [when it's to start, the clock when asked]
      const start = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = function (when = 0, ...rest) {
        if (this.buffer.numberOfChannels === 2) window.starts.push([when, this.context.currentTime]);
        window.clock = this.context;
        return start.call(this, when, ...rest);
      };
    });
    await bootApp(page, "/app/");
    const player = page.locator("song-player").first();
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "30.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "30 s", controls: { keys: "C::maj7, A::min9", seconds: 30 } })) });
    await expect(player).toContainText("0:30", { timeout: 60_000 });
    await expect(player.locator(".play")).toBeEnabled({ timeout: 60_000 });
    await player.evaluate((el) => { el.start(); el.stop(); }); // the page's audio clock is running
    await expect.poll(() => page.evaluate(() => !!window.clock)).toBe(true);
    const at = await player.evaluate((el) => {
      window.starts = [];
      const at = window.clock.currentTime + 8;
      el.start(at);
      return at;
    });
    await expect.poll(() => page.evaluate(() => window.starts.length), { timeout: 15_000 }).toBeGreaterThan(0);
    const [[first]] = await page.evaluate(() => window.starts);
    expect(first).toBeCloseTo(at, 2);
    await player.evaluate((el) => el.stop());
  });

  // An hour's take as floats ready to play is 1.2 GB; kept 16-bit, as its WAV, 600 MB.
  test("a long take is made into sound only a few seconds ahead of where it plays", async ({ page }) => {
    await page.addInitScript(() => {
      window.ready = 0; // seconds of stereo audio made ready to play
      const make = AudioContext.prototype.createBuffer;
      AudioContext.prototype.createBuffer = function (channels, frames, rate) {
        if (channels === 2) window.ready += frames / rate;
        return make.call(this, channels, frames, rate);
      };
    });
    await bootApp(page, "/app/");
    const player = page.locator("song-player").first();
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "600.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "600 s", controls: { keys: "C::maj7, A::min9", seconds: 600 } })) });
    await expect(player).toContainText("10:00", { timeout: 60_000 });
    const downloading = page.waitForEvent("download", { timeout: 60_000 });
    await page.getByRole("button", { name: /WAV/ }).click();
    await downloading; // all of it is made
    expect(await page.evaluate(() => window.ready), "none before it plays").toBe(0);

    await player.evaluate((el) => el.start());
    await page.waitForTimeout(7000);
    const ready = await page.evaluate(() => window.ready);
    expect(ready, "it keeps making more as it plays").toBeGreaterThan(9);
    expect(ready, "but not the rest of the take").toBeLessThan(16);

    await player.evaluate((el) => { el.currentTime = 300; });
    await page.waitForTimeout(1000);
    expect(await player.evaluate((el) => el.currentTime)).toBeGreaterThan(300.5);
    expect(await page.evaluate(() => window.ready), "from where it was moved to").toBeLessThan(ready + 8);
    await player.evaluate((el) => el.stop());
  });

  // A take plays as soon as its first audio is made; the far end of a long one comes later.
  test("a long take's far end waits until it's made, and says so, and so does the WAV", async ({ page }) => {
    await bootApp(page, "/app/");
    const player = page.locator("song-player").first();
    const say = player.locator(".say");
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "long.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "Half an hour", controls: {
        keys: "D::min9, G::13, C::maj7, A::7", seconds: 1800, satb_style: "counterpoint",
        bass_style: "walking", perc_main: "ebg,eg,ecg,eg" } })) });
    await expect(player).toContainText("30:00", { timeout: 60_000 });
    await expect(player.locator(".play")).toBeEnabled({ timeout: 60_000 });
    const downloading = page.waitForEvent("download", { timeout: 120_000 });
    await page.getByRole("button", { name: /WAV/ }).click();
    await expect(say).toHaveText(/^Making the rest of the take for the WAV: \d+:\d\d of 30:00\.$/);

    await player.evaluate((el) => { el.currentTime = 1780; el.start(); });
    await expect(say).toHaveText(/^Made up to \d+:\d\d so far: it plays from 29:40 when it gets there\.$/);
    expect(await player.evaluate((el) => [el.playing, el.currentTime])).toEqual([false, 1780]);
    await page.waitForTimeout(1500);
    expect(await player.evaluate((el) => el.currentTime), "the clock waits too").toBe(1780);

    await expect.poll(() => player.evaluate((el) => el.playing), { timeout: 120_000 }).toBe(true);
    // From 29:40, not from where the audio had got to; its clock starts the player's
    // 30 ms lead (LEAD) before the sound, so it can read a moment short of it.
    expect(await player.evaluate((el) => el.currentTime)).toBeGreaterThanOrEqual(1779.9);
    await downloading;
    await expect(say).toBeHidden();
    await player.evaluate((el) => el.stop());
  });
});
