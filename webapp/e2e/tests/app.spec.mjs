// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The web instrument (/app/), running its engine in the browser.
import { readFile } from "node:fs/promises";
import { bootApp, bootWith, expect, FONT, openFromLibrary, systemFonts, test, control } from "./fixtures.mjs";

const status = (page) => page.locator(".statustext");
const player = (page) => page.locator("song-player").first();
// No warning or error on screen. A take's warnings come with its notes and a warning
// lasts 8 s, so look once, after a moment: a retrying assertion would wait for one
// to fade, and pass.
/** Whether the take that plays sends this controller: [channel from 0, control, value],
 *  as [9, 7, 66] for the drums' volume to 66. Its MIDI is read in full, running status
 *  and all. */
/** What the take sends besides notes: its controllers, [channel, control, value], and its
 *  sound changes, [channel, program], in order. */
const takeSends = (page, which = player(page)) => which.evaluate(async (el) => {
  // Before the first take there's no src, and fetching "" gives the page itself: read as
  // MIDI, its HTML holds the page's only thread for some twenty seconds on a slow machine.
  if (!el.src?.startsWith("blob:")) return { sent: [], programs: [] };
  const m = new Uint8Array(await (await fetch(el.src)).arrayBuffer());
  const sent = [], programs = [];
  let at = 14; // past the header
  while (at < m.length) {
    const end = at + 8 + ((m[at + 4] << 24) | (m[at + 5] << 16) | (m[at + 6] << 8) | m[at + 7]);
    let i = at + 8, status = 0;
    const length = () => { let n = 0, b; do { b = m[i++]; n = (n << 7) | (b & 0x7f); } while (b & 0x80); return n; };
    while (i < end) {
      length(); // the time since the last event
      if (m[i] & 0x80) status = m[i++];
      // (A length is read before it's added: `i += length()` would add it to the old i.)
      if (status === 0xff) { i++; const n = length(); i += n; } else if (status === 0xf0 || status === 0xf7) { const n = length(); i += n; }
      else if ((status & 0xf0) === 0xc0) programs.push([status & 0x0f, m[i++]]);
      else if ((status & 0xf0) === 0xd0) i += 1;
      else {
        if ((status & 0xf0) === 0xb0) sent.push([status & 0x0f, m[i], m[i + 1]]);
        i += 2;
      }
    }
    at = end;
  }
  return { sent, programs };
});

const takeHas = async (page, [channel, control, value]) => (await takeSends(page)).sent
  .some(([ch, c, v]) => ch === channel && c === control && v === value);

/** The sound each voice starts on: soprano, alto, tenor, bass. */
const firstSounds = async (page) => {
  const first = {};
  for (const [ch, program] of (await takeSends(page)).programs) first[ch] ??= program;
  return [0, 1, 2, 3].map((ch) => first[ch]);
};

const noWarning = async (page) => {
  await page.waitForTimeout(500);
  expect(await page.locator(".toast-warning, .toast-error").count()).toBe(0);
};

/** Notes loaded into the main player (0 until a song is in). */
const playerNotes = (page) =>
  player(page).evaluate((el) => el.notes.length);

test.describe("web instrument", () => {
  test("boots the engine at home: one chord, held, and no drums", { tag: "@webkit" }, async ({ page }) => {
    await bootApp(page, "/app/");
    await expect(status(page)).toHaveText("ready");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(100);
    expect(await player(page).evaluate((el) => ({
      pitches: [...new Set(el.notes.map((n) => n.pitch % 12))].sort((a, b) => a - b),
      drums: el.notes.some((n) => n.drum),
    }))).toEqual({ pitches: [0, 4, 7, 11], drums: false });
    await expect(page.locator(".piano-roll")).toBeVisible();
    // The /api calls were answered in the page: nothing hit the network.
    const apiRequests = [];
    page.on("request", (r) => { if (new URL(r.url()).pathname.startsWith("/api/")) apiRequests.push(r.url()); });
    await page.getByRole("button", { name: /new take/i }).click();
    await expect(status(page)).toHaveText("ready");
    expect(apiRequests).toEqual([]);
    // Served locally, it says it's the development build (the public site names its nightly).
    await expect(page.locator(".footer .build")).toHaveText("Development build");
  });

  test("+ New opens the engine's groove, with drums and without a warning", async ({ page }) => {
    await bootApp(page, "/app/");
    await expect(status(page)).toHaveText("ready");
    await page.getByRole("button", { name: "+ New" }).click();
    await expect(control(page, "keys").locator("textarea"))
      .toHaveValue("C::maj7, A::min9, D::min7, G::13");
    await expect(status(page)).toHaveText("ready");
    await expect.poll(() => player(page).evaluate((el) => el.notes.some((n) => n.drum))).toBe(true);
    await noWarning(page);
  });

  test("a new take regenerates, and the player plays it", { tag: "@webkit" }, async ({ page }) => {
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
    await expect(page.locator(".lib-row", { hasText: "Leaving Home" })).toBeVisible();
    await expect(page.locator(".lib-empty")).toContainText("Nothing saved yet");

    await tab("Song").click();
    await expect(page.getByRole("button", { name: /Generate & Play/ })).toBeVisible();

    await tab("Editor").click();
    await expect(page.locator(".module-name", { hasText: "Chords" })).toBeVisible();

    await tab("Docs").click();
    await expect(page.locator(".docs-body h1").first()).toContainText(/Leave home/);
    await page.locator(".docs-navitem", { hasText: "Chord recipes" }).click();
    await expect(page.getByPlaceholder("search recipes…")).toBeVisible();

    await tab("Listen").click();
    await expect(player(page)).toBeVisible();
  });

  test("Home goes back home, and says so", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: "+ New" }).click();
    await expect.poll(() => player(page).evaluate((el) => el.notes.some((n) => n.drum))).toBe(true);
    page.once("dialog", (d) => d.accept());
    await page.locator(".song-actions").getByRole("button", { name: "⌂ Home" }).click();
    await expect(page.locator(".toast-info")).toContainText("Back home: one Cmaj7, held.");
    await expect.poll(() => player(page).evaluate((el) => ({
      pitches: [...new Set(el.notes.map((n) => n.pitch % 12))].sort((a, b) => a - b),
      drums: el.notes.some((n) => n.drum),
    }))).toEqual({ pitches: [0, 4, 7, 11], drums: false });
  });

  test("the strip of bars is as wide as the piano roll, and a song's lead is called lead", async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await bootApp(page, "/app/");
    await openFromLibrary(page, "Leaving Home");
    await page.locator(".tabbar .tab", { hasText: "Listen" }).click();
    await expect(status(page)).toHaveText("ready");
    await expect(page.locator(".stem", { hasText: /^lead/ })).toHaveCount(1);
    await expect(page.locator(".stem", { hasText: /^ch\d/ })).toHaveCount(0);

    const right = (sel) => page.locator(sel).evaluate((el) => el.getBoundingClientRect().right);
    const roll = await right(".piano-roll");
    const lastBar = await page.locator(".waveform-bar").last()
      .evaluate((el) => el.getBoundingClientRect().right);
    expect(roll - lastBar).toBeLessThan(12); // the strip's own padding and border
  });

  test("loading a song from the library generates it", async ({ page }) => {
    await bootWith(page);
    await openFromLibrary(page, "First Tune");
    await expect(page.locator(".song-current")).toContainText("First Tune");
    await expect(status(page)).toHaveText("ready");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
  });

  test("loading a song renders it once, and the Time module shows its length", async ({ page }) => {
    // A second render would replace the take in the player, and stop it.
    await page.addInitScript(() => {
      window.takes = 0;
      const create = URL.createObjectURL.bind(URL);
      URL.createObjectURL = (blob) => {
        if (blob.type === "audio/midi") window.takes += 1;
        return create(blob);
      };
    });
    await bootWith(page);
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    await page.waitForTimeout(3000); // let the opening take settle
    const takes = () => page.evaluate(() => window.takes);
    const before = await takes();

    await openFromLibrary(page, "First Tune");
    await expect.poll(takes).toBe(before + 1);
    await page.waitForTimeout(3000); // past the re-render delay, and a render
    expect(await takes()).toBe(before + 1);

    const length = await player(page).evaluate((el) => Math.round(el.seconds));
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
    const shown = control(page, "seconds");
    const seconds = Number((await shown.locator(".knob-val").innerText()).match(/\d+/)[0]);
    expect(Math.abs(seconds - length)).toBeLessThanOrEqual(2);
  });

  test("with a song loaded, controls that don't apply are greyed out and the rest change it", async ({ page }) => {
    await bootWith(page);
    await openFromLibrary(page, "First Tune");
    await expect(page.locator(".song-current")).toContainText("First Tune");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
    await expect(page.locator(".rack-note")).toBeVisible();
    for (const name of ["keys", "seconds", "random_roots"]) {
      await expect(field(page, name)).toHaveJSProperty("disabled", true);
    }
    await expect(field(page, "seconds").getByRole("slider")).toBeDisabled(); // no key turns it either
    for (const name of ["chords", "seed", "swing", "voicing", "perc_main"]) {
      await expect(field(page, name)).toHaveJSProperty("disabled", false);
    }

    const before = await player(page).evaluate((el) => el.src);
    await field(page, "chords_order").getByRole("button", { name: "random" }).click();
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(before);

    page.once("dialog", (d) => d.accept()); // the song was changed
    await page.getByRole("button", { name: "+ New" }).click(); // a groove: all of it applies
    await expect(page.locator(".rack-note")).toHaveCount(0);
    await expect(field(page, "keys")).toHaveJSProperty("disabled", false);
  });

  const openTab = (page, name) => page.locator(".tabbar .tab", { hasText: name }).click();
  // A song saved in this browser, as its file has it.
  const saved = (page, title) => page.evaluate(async (want) => {
    const { songs } = await (await fetch("/api/songs")).json();
    const { name } = songs.find((s) => s.user && s.title === want);
    return (await (await fetch(`/api/songs/${name}/raw`)).json()).song;
  }, title);
  // Generate & Play in the Song tab: the new take, then the Listen tab it opens a moment
  // later, then back to Song, every section's groove open.
  const playFromSongTab = async (page) => {
    const before = await player(page).evaluate((el) => el.src);
    await page.getByRole("button", { name: /Generate & Play/ }).click();
    await page.waitForFunction((old) => document.querySelector("song-player").src !== old, before);
    await expect(page.locator(".tabbar .tab.on")).toContainText("Listen");
    await openTab(page, "Song");
    for (const groove of await page.locator(".song-section details").all()) {
      await groove.evaluate((el) => { el.open = true; });
    }
  };
  // Open a song file, as the Song tab's "open" does.
  const openSong = async (page, title, song) => {
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "settings.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: title, controls: { song_yaml: song } })),
    });
    await expect(page.locator(".song-current")).toHaveText(title);
  };
  const tempo = (page) => player(page).evaluate(
    (el) => Math.round(el.bpm));
  const exported = async (page) => {
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: /Export/ }).click();
    return readFile(await (await downloading).path());
  };

  test("an edited song stays in the Song editor, and is what plays from then on", async ({ page }) => {
    await bootWith(page);
    await openFromLibrary(page, "First Tune");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    const title = page.locator(".song-title-input");
    const chords = page.locator(".song-section textarea").first();

    // Edits are still there after a look at another tab.
    await openTab(page, "Song");
    await title.fill("My Version");
    await page.locator(".song-tempo input").fill("151");
    await openTab(page, "Docs");
    await openTab(page, "Song");
    await expect(title).toHaveValue("My Version");

    // Playing it makes it what's loaded, and keeps the controls the edit didn't touch.
    await page.getByRole("button", { name: /new take/i }).click();
    const { controls: { seed } } = JSON.parse(await exported(page));
    await page.getByRole("button", { name: /Generate & Play/ }).click();
    await expect(player(page)).toBeVisible(); // the Listen tab
    await expect.poll(() => tempo(page)).toBe(151);
    await expect(page.locator(".song-current")).toHaveText("My Version");
    await expect(page.locator(".transport-bpm")).toContainText("151");
    expect(JSON.parse(await exported(page)).controls.seed).toBe(seed);

    // A new take is of the edited song, and the editor still has it.
    const before = await player(page).evaluate((el) => el.src);
    await page.getByRole("button", { name: /new take/i }).click();
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(before);
    await expect.poll(() => tempo(page)).toBe(151);
    await openTab(page, "Song");
    await expect(title).toHaveValue("My Version");

    // Saving plays the version saved; the library has it, and it opens.
    await page.locator(".song-tempo input").fill("163");
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toContainText("My Version");
    await expect.poll(() => tempo(page)).toBe(163);
    await openTab(page, "Library");
    await expect(page.locator(".lib-row.active", { hasText: "My Version" })).toBeVisible();

    // A song that can't play says so, and stays in the editor to be fixed.
    await openTab(page, "Song");
    await chords.fill("ZZ::maj7");
    await page.getByRole("button", { name: /Generate & Play/ }).click();
    await expect(page.locator(".toast-error")).toBeVisible();
    await expect(chords).toHaveValue("ZZ::maj7");

    page.once("dialog", (d) => d.accept()); // the broken chord isn't saved
    await page.getByRole("button", { name: "+ New" }).click(); // a blank song again
    await openTab(page, "Song");
    await expect(title).toHaveValue("Untitled song");
    await expect(chords).toHaveValue("C::maj7, A::min9, D::min7, G::13"); // + New's chart
  });

  test("Generate & Play works while another take renders, and opens on its own take", async ({ page }) => {
    await bootWith(page);
    await openFromLibrary(page, "First Tune");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    await openTab(page, "Song");
    await page.locator(".song-tempo input").fill("151");

    await page.evaluate(() => {
      // The next take comes in just after the song does.
      const send = window.fetch;
      let songIsIn;
      const song = new Promise((resolve) => { songIsIn = resolve; });
      let held = false;
      window.fetch = async (url, init) => {
        const hold = !held && String(url).includes("/api/generate");
        held ||= hold;
        const answer = await send(url, init);
        if (String(url).includes("/api/song/emit")) songIsIn();
        if (hold) { await song; await new Promise((r) => setTimeout(r, 100)); }
        return answer;
      };
      // The take in the player when the Listen tab opens.
      const look = () => {
        const tab = document.querySelector(".tabbar .tab.on").textContent;
        if (tab.includes("Listen")) window.openedOn = document.querySelector("song-player").src;
        else requestAnimationFrame(look);
      };
      look();
    });

    // It starts rendering between pressing the button and letting go.
    await page.getByRole("button", { name: /Generate & Play/ }).hover();
    await page.getByRole("button", { name: /new take/i }).evaluate((el) => el.click());
    await page.mouse.down();
    await expect(status(page)).toContainText("generating");
    await page.mouse.up();

    await expect.poll(() => tempo(page)).toBe(151);
    // The take reaches the player a moment before the Listen tab opens on it.
    await expect(page.locator(".tabbar .tab.on")).toContainText("Listen");
    await expect(player(page)).toBeVisible();
    await expect.poll(() => page.evaluate(() => window.openedOn)).toBeTruthy();
    expect(await page.evaluate(() => window.openedOn)).toBe(await player(page).evaluate((el) => el.src));
  });

  test("the last thing you open is what you get, however slowly the one before it loads", async ({ page }) => {
    await bootWith(page);
    await page.evaluate(() => {
      const send = window.fetch;
      window.fetch = async (url, init) => {
        const answer = await send(url, init);
        if (String(url).endsWith("/api/songs/first-tune")) await new Promise((go) => { window.letItIn = go; });
        return answer;
      };
    });
    const current = page.locator(".song-current");
    const afterASlowSong = async (openNext, title) => {
      await openFromLibrary(page, "First Tune");
      await page.waitForFunction(() => window.letItIn);
      await openNext();
      await expect(current).toHaveText(title);
      await page.evaluate(async () => {
        window.letItIn();
        window.letItIn = null;
        await new Promise((r) => setTimeout(r, 300)); // it would be in by now
      });
      expect(await current.textContent()).toBe(title);
    };

    await afterASlowSong(() => openFromLibrary(page, "Second Tune"), "Second Tune");
    await afterASlowSong(() => page.locator(".song-actions input[type=file]").setInputFiles({
      name: "settings.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "Imported", controls: { keys: "C::maj7", seconds: 4 } })),
    }), "Imported");
    await afterASlowSong(async () => {
      await openTab(page, "Song");
      await page.getByRole("button", { name: /Generate & Play/ }).click();
    }, "Untitled song");
    await afterASlowSong(() => page.getByRole("button", { name: "+ New" }).click(), "untitled");
  });

  test("the Song editor opens the song that's loaded, wherever it came from", async ({ page }) => {
    await bootWith(page, { presets: {
      "slow-tune": { title: "Slow One", spec: { song: "songs/user/first-tune.yml", bpm: 70 } } } });
    await openFromLibrary(page, "First Tune");
    await expect(page.locator(".song-current")).toContainText("First Tune");
    const title = page.locator(".song-title-input");
    const importSettings = (buffer) => page.locator(".song-actions input[type=file]")
      .setInputFiles({ name: "settings.json", mimeType: "application/json", buffer });

    // a settings file with a song in it
    const song = "title: Test Tune\ntempo: 137\nsections:\n- name: A\n  keys: C::min7, F::7\n";
    const songFile = Buffer.from(JSON.stringify({ name: "Test Tune", controls: { song_yaml: song, bpm: 137 } }));
    await importSettings(songFile);
    await expect(page.locator(".song-current")).toContainText("Test Tune");
    // It plays with its own settings, not the last song's tempo and drums.
    await expect.poll(() => player(page).evaluate((el) => ({
      tempo: Math.round(el.bpm),
      drums: el.notes.some((n) => n.drum),
    }))).toEqual({ tempo: 137, drums: false });
    await openTab(page, "Song");
    await expect(title).toHaveValue("Test Tune");
    await expect(page.locator(".song-section textarea").first()).toHaveValue(/C::min7/);
    const saved = await exported(page);

    await openFromLibrary(page, "Second Tune");
    await expect(page.locator(".song-current")).toContainText("Second Tune");
    await openTab(page, "Song");
    await expect(title).toHaveValue("Second Tune");

    await importSettings(saved); // the settings the app saved for it
    await expect(page.locator(".song-current")).toContainText("Test Tune");
    await openTab(page, "Song");
    await expect(title).toHaveValue("Test Tune");

    await openFromLibrary(page, "Slow One"); // a preset of a song
    await expect(page.locator(".toast-success", { hasText: "Loaded: Slow One" })).toBeVisible();
    await expect.poll(() => tempo(page)).toBe(70);
    await openTab(page, "Song");
    await expect(title).toHaveValue("First Tune");

    // A song begun over a groove stays while you try other grooves.
    const groove = (name) => Buffer.from(JSON.stringify({ name, controls: { keys: "C::maj7", seconds: 4 } }));
    await importSettings(groove("One"));
    await expect(page.locator(".song-current")).toContainText("One");
    await openTab(page, "Song");
    await expect(title).toHaveValue("Untitled song");
    await title.fill("Begun");
    await importSettings(groove("Two"));
    await expect(page.locator(".song-current")).toContainText("Two");
    await openTab(page, "Song");
    await expect(title).toHaveValue("Begun");
  });

  // A field of the Editor, by the setting it sets.
  const field = (page, name) => control(page, name).locator("> fieldset");

  test("an emptied field is one that isn't set", async ({ page }) => {
    await bootApp(page, "/app/");
    const song = `
      title: Bare Bones
      defaults: {perc: {main: "qb,qc"}}
      sections: [{name: A, keys: "C::maj7*8", repeat: 3, tempo: 90, perc: {main: "qg"}}]`;
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "settings.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "Bare Bones", controls: { song_yaml: song } })),
    });
    await expect(page.locator(".song-current")).toHaveText("Bare Bones");

    // What the song doesn't set shows what the engine plays, not a guess.
    await openTab(page, "Song");
    const shown = (label) => page.locator(".song-deffield", { hasText: label }).locator("input");
    for (const [label, plays] of [["voicing", "static"], ["chord len", "e"], ["instrument", "epiano"]]) {
      await expect(shown(label)).toHaveValue("");
      await expect(shown(label)).toHaveAttribute("placeholder", plays);
    }

    // Emptied, a field is the song's default again: not 0, and not silence.
    await shown("voicing").fill("block");
    await shown("voicing").fill("");
    const section = page.locator(".song-section");
    await page.locator(".song-tempo input").fill("99");
    await page.locator(".song-tempo input").fill("");
    await section.locator("summary", { hasText: "groove" }).click();
    for (const input of await section.locator("input[type=number]:visible, input.path:visible").all()) await input.fill("");
    await section.getByPlaceholder(/blank = song default/).fill("");
    await page.getByRole("button", { name: /Generate & Play/ }).click();
    await expect(player(page)).toBeVisible();
    await expect.poll(() => player(page).evaluate(
      (el) => [...new Set(el.notes.filter((n) => n.drum).map((n) => n.pitch))].sort()))
      .toEqual([36, 38]); // the song's kick and snare
    expect(await tempo(page)).toBe(120);
    await noWarning(page);

    // On the rack: a knob keeps its value, and text goes back to its default.
    page.once("dialog", (d) => d.accept());
    await page.getByRole("button", { name: "+ New" }).click();
    const knob = field(page, "perc_fill_rate").locator(".fill-rate > .knob");
    await knob.locator(".knob-val").click();
    await knob.locator("input").fill("");
    await knob.locator("input").press("Enter");
    await expect(knob.locator(".knob-val")).toHaveText("0.20");
    // The ghost drum is picked from the drums, so it can't be emptied: it starts at its default.
    await expect(field(page, "perc_ghost_note").locator("select")).toHaveValue("c");
  });

  test("an empty melody box says what plays: the song's melody, or none", async ({ page }) => {
    // It once said "(blank = no lead)", but a melody takes the soprano's place and the lead
    // is another line; and an emptied box was saved as melody: '', which silences a melody
    // the song's defaults give every section.
    await bootApp(page, "/app/");
    const melody = (i) => page.locator(".song-section").nth(i).locator(".song-field", { hasText: "melody" })
      .locator("textarea");

    // A new song has no melody, and its boxes say so.
    await openTab(page, "Song");
    await expect(melody(0)).toHaveValue("");
    await expect(melody(0)).toHaveAttribute("placeholder", /blank = no melody/);
    await expect(melody(0)).not.toHaveAttribute("placeholder", /lead/);
    await page.getByRole("button", { name: "+ Add section" }).click();
    await melody(1).fill("q1 q2");
    await melody(1).fill("");
    await page.locator(".song-title-input").fill("No Tune");
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “No Tune”");
    expect((await saved(page, "No Tune")).sections.map((s) => "melody" in s)).toEqual([false, false]);

    // A song whose defaults have a melody: an empty box plays it, and shows it.
    const song = `
      title: Shared Tune
      defaults: {melody: "q5 h1'"}
      sections: [{name: A, keys: "C::maj7*4"}, {name: B, keys: "F::maj7*4", melody: "q1 q2"}]`;
    page.once("dialog", (d) => d.accept());
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "settings.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "Shared Tune", controls: { song_yaml: song } })),
    });
    await expect(page.locator(".song-current")).toHaveText("Shared Tune");
    await openTab(page, "Song");
    await expect(melody(0)).toHaveValue("");
    await expect(melody(0)).toHaveAttribute("placeholder", "q5 h1'");
    await melody(1).fill("");
    await expect(melody(1)).toHaveAttribute("placeholder", "q5 h1'");
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “Shared Tune”");
    expect((await saved(page, "Shared Tune")).sections.map((s) => "melody" in s)).toEqual([false, false]);
  });

  test("a section's fill patterns are written as on the rack, and its fill rate says when it has none", async ({ page }) => {
    // A fill rate with no fill patterns plays the main pattern unchanged: the Song tab
    // greys it out, and the engine warns.
    await bootApp(page, "/app/");
    await openSong(page, "Fills", `
      title: Fills
      defaults: {perc: {main: "eb,eg,ec,eg"}}
      sections:
        - {name: A, keys: "C::maj7*2", perc: {fill_rate: 0.5}}
        - {name: B, keys: "F::maj7*2", perc: {fill_rate: 0.5, interrupters: ["ss,ss,ss,ss,qb,qb"]}}`);
    await openTab(page, "Song");
    const section = (i) => page.locator(".song-section").nth(i);
    const fillRate = (i) => section(i).locator(".song-field", { hasText: "fill rate" });
    const patterns = (i) => section(i).locator(".song-field", { hasText: "fill patterns" }).locator(".perc-text");
    await playFromSongTab(page);
    await expect(fillRate(0)).toHaveClass(/\bidle\b/);
    await expect(fillRate(0)).toHaveAttribute("title", "Does nothing without fill patterns to play.");
    await expect(fillRate(1)).not.toHaveClass(/\bidle\b/);
    await expect(patterns(1)).toHaveValue("ss,ss,ss,ss,qb,qb");
    await expect(page.locator(".toast-warning")).toContainText(
      "perc.fill_rate does nothing without fill patterns to play (perc.interrupters), in section A.");

    // Give A a fill pattern, on the same drum editor as the rack's.
    await section(0).getByRole("button", { name: "+ motif" }).click();
    await patterns(0).fill("sc,sc,sc,sc,qb,qb");
    await patterns(0).blur();
    await expect(fillRate(0)).not.toHaveClass(/\bidle\b/);
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “Fills”");
    expect((await saved(page, "Fills")).sections.map((s) => s.perc.interrupters))
      .toEqual([["sc,sc,sc,sc,qb,qb"], ["ss,ss,ss,ss,qb,qb"]]);

    // Take it away, and the fill rate says so again; the song keeps no empty list.
    await section(0).locator(".perc-row .cx").click();
    await expect(fillRate(0)).toHaveClass(/\bidle\b/);
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect.poll(async () => "interrupters" in (await saved(page, "Fills")).sections[0].perc).toBe(false);
  });

  test("a section's settings that move show their paths, take one typed, play it and keep it", async ({ page }) => {
    await bootApp(page, "/app/");
    await openSong(page, "Paths", `
      title: Paths
      sections:
        - {name: A, keys: "C::maj7*2", beats: 16, tempo: "80:110", mix: {soprano: {vol: "40:100"}},
           perc: {main: "eb,eg,ec,eg", interrupters: ["ss,ss,ss,ss"], fill_rate: 0.2}}
        - {name: B, keys: "F::maj7*2", beats: 8}`);
    await openTab(page, "Song");
    const section = (i) => page.locator(".song-section").nth(i);
    const soprano = (i) => section(i).getByLabel("soprano vol");
    const fillRate = (i) => section(i).locator(".song-field", { hasText: "fill rate" }).locator("input");
    await expect(section(0).locator(".song-inline-num input.path")).toHaveValue("80:110");
    await expect(soprano(0)).toHaveValue("40:100");
    await expect(soprano(1)).toHaveAttribute("placeholder", "100"); // where A's path ends, carried on

    await section(0).locator("summary", { hasText: "groove" }).click();
    await fillRate(0).fill("0:0.6");
    await playFromSongTab(page);
    await noWarning(page);
    await expect.poll(() => player(page).evaluate((el) => el.notes.filter((n) => n.drum).length))
      .toBeGreaterThan(0);
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “Paths”");
    const kept = (await saved(page, "Paths")).sections[0];
    expect([kept.tempo, kept.perc.fill_rate, kept.mix.soprano.vol]).toEqual(["80:110", "0:0.6", "40:100"]);
  });

  test("a section's fill and crash lead into the next, and play as the song file that says the same", async ({ page }) => {
    await bootApp(page, "/app/");
    const song = (title, transition = "") => `
      title: ${title}
      defaults: {perc: {main: "eb,eg,ec,eg", interrupters: ["sc,sc,sc,sc,qb,qb"]}}
      sections:
        - {name: A, keys: "C::maj7*2"${transition}}
        - {name: B, keys: "F::maj7*2"}`;
    const section = (i) => page.locator(".song-section").nth(i);
    const fill = (i) => section(i).locator(".song-field", { hasText: "fill at the end" });
    const crash = (i) => section(i).locator(".song-field", { hasText: "crash on the next section" });
    const drums = async () => {
      await playFromSongTab(page);
      return player(page).evaluate((el) => el.notes.filter((n) => n.drum)
        .map((n) => `${n.pitch}@${n.start.toFixed(3)}`));
    };

    await openSong(page, "Into B", song("Into B"));
    await openTab(page, "Song");
    const cut = await drums();
    // The last section has nothing to crash into.
    await expect(crash(1)).toHaveClass(/\bidle\b/);
    await expect(crash(1)).toHaveAttribute("title", "Does nothing on the last section: nothing comes after it.");
    await expect(crash(0)).not.toHaveClass(/\bidle\b/);

    await fill(0).locator("input").fill("4");
    await crash(0).getByRole("switch").click();
    const fromTab = await drums();
    expect(fromTab).not.toEqual(cut);
    expect(fromTab.filter((n) => n.startsWith("49@"))).toHaveLength(1); // the crash, once
    await noWarning(page);
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “Into B”");
    expect((await saved(page, "Into B")).sections.map((s) => s.transition))
      .toEqual([{ fill: 4, crash: true }, undefined]);

    // The song file that says the same plays the same notes.
    await openSong(page, "From the file", song("From the file", ", transition: {fill: 4, crash: true}"));
    await openTab(page, "Song");
    expect(await drums()).toEqual(fromTab);
    await expect(fill(0).locator("input")).toHaveValue("4");
    await expect(crash(0).getByRole("switch")).toHaveAttribute("aria-checked", "true");

    // Switched off and emptied, the section keeps no transition.
    await crash(0).getByRole("switch").click();
    await fill(0).locator("input").fill("");
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “From the file”"); // its first save
    expect("transition" in (await saved(page, "From the file")).sections[0]).toBe(false);
  });

  test("a feel on the rack sets swing, ghost notes, pocket and the bass lock, and stays lit until one is turned", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: "+ New" }).click();
    await openTab(page, "Editor");
    const param = (name) => control(page, name);
    const feels = param("feel").locator(".seg");
    const lit = param("feel").locator(".seg.on");
    const knob = (name) => param(name).locator(".knob-val");
    const lock = param("bass_lock_kick").getByRole("switch");
    const pocket = param("perc_pocket").locator("input");

    await expect(feels).toHaveText(["tight", "laidback", "swing", "funk"]);
    await expect(lit).toHaveText("tight"); // the new groove's controls are tight's values

    // funk names all four.
    const before = await player(page).evaluate((el) => el.src);
    await feels.filter({ hasText: "funk" }).click();
    await expect(knob("swing")).toHaveText("0.225"); // finer than its step, shown as it is
    // Opening its number and pressing Enter, unchanged, leaves it as it is.
    await knob("swing").click();
    await expect(param("swing").locator("input.knob-edit")).toHaveValue("0.225");
    await param("swing").locator("input.knob-edit").press("Enter");
    await expect(knob("swing")).toHaveText("0.225");
    await expect(knob("perc_ghost_rate")).toHaveText("0.22");
    await expect(pocket).toHaveValue("c:0.015,d:0.015");
    await expect(lock).toHaveAttribute("aria-checked", "true");
    await expect(lit).toHaveText("funk");
    await page.waitForFunction((old) => document.querySelector("song-player").src !== old, before);
    await noWarning(page);

    // Turn one of them and no feel is lit; the rest stay where funk put them.
    await knob("swing").click();
    await param("swing").locator("input").fill("0.3");
    await param("swing").locator("input").press("Enter");
    await expect(lit).toHaveCount(0);
    await expect(pocket).toHaveValue("c:0.015,d:0.015");

    // tight names no bass lock, and still turns funk's off: a feel sets all four.
    await feels.filter({ hasText: "tight" }).click();
    await expect(knob("swing")).toHaveText("0.00");
    await expect(knob("perc_ghost_rate")).toHaveText("0.00");
    await expect(pocket).toHaveValue("");
    await expect(lock).toHaveAttribute("aria-checked", "false");
    await expect(lit).toHaveText("tight");
  });

  test("a feel is set in the Song tab as in a song file: for the song, or for one section", async ({ page }) => {
    await bootApp(page, "/app/");
    const songFeel = page.locator(".song-deffield", { hasText: "feel" }).locator("input");
    const feel = (i) => page.locator(".song-section").nth(i).locator(".song-field", { hasText: "feel" })
      .locator("input");
    const save = async (title) => {
      await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
      await expect(page.locator(".song-savemsg")).toHaveText(`saved as “${title}”`);
      return saved(page, title);
    };

    // A song file's feels show, and an edit keeps them.
    await openSong(page, "Felt", `
      title: Felt
      defaults: {feel: swing}
      sections: [{name: A, keys: "C::maj7*4"}, {name: B, keys: "F::maj7*4", feel: funk}]`);
    await openTab(page, "Song");
    await expect(songFeel).toHaveValue("swing");
    await expect(feel(0)).toHaveValue("");
    await expect(feel(0)).toHaveAttribute("placeholder", "swing"); // the song's
    await expect(feel(1)).toHaveValue("funk");
    await page.locator(".song-section").nth(0).locator("input[type=number]").first().fill("2");
    let song = await save("Felt");
    expect([song.defaults.feel, song.sections.map((s) => s.feel)]).toEqual(["swing", [undefined, "funk"]]);

    // The engine's feels are the choices; an emptied box is no feel.
    expect(await page.locator("datalist#feels option").evaluateAll((os) => os.map((o) => o.value)))
      .toEqual(["tight", "laidback", "swing", "funk"]);
    await songFeel.fill("");
    await expect(feel(0)).toHaveAttribute("placeholder", "none");
    await page.locator(".song-section").nth(1).locator("summary", { hasText: "groove" }).click();
    await feel(1).fill("");
    song = await save("Felt");
    expect(["feel" in song.defaults, song.sections.map((s) => "feel" in s)]).toEqual([false, [false, false]]);

    // And it plays: at 120 a straight eighth hat is every 0.25 s; swing moves the
    // off-beats later.
    await openSong(page, "Hats", `
      title: Hats
      tempo: 120
      defaults: {perc: {main: "eg"}}
      sections: [{name: A, keys: "C::maj7*2"}]`);
    await openTab(page, "Song");
    const offGrid = async () => {
      await playFromSongTab(page);
      return player(page).evaluate((el) => el.notes.filter((n) => n.drum)
        .filter((n) => Math.abs(n.start / 0.25 - Math.round(n.start / 0.25)) > 0.01).length);
    };
    expect(await offGrid()).toBe(0);
    await songFeel.fill("swing");
    expect(await offGrid()).toBeGreaterThan(0);
    await noWarning(page);
  });

  for (const width of [320, 390]) {
    test(`on a phone ${width} wide nothing slides the page sideways, the drum grid included`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await bootApp(page, "/app/");
      await page.getByRole("button", { name: "+ New" }).click();
      const pageWidth = () => page.evaluate(() => document.documentElement.scrollWidth);
      for (const tab of await page.locator(".tabbar .tab").all()) {
        await tab.click();
        expect(await pageWidth(), await tab.textContent()).toBe(width);
      }
      await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
      for (const section of await page.locator(".module-picker-btn").all()) {
        await section.click();
        await expect(section).toHaveClass(/active/);
        expect(await pageWidth(), await section.textContent()).toBe(width);
      }

      await page.locator(".module-picker-btn", { hasText: "Drums" }).click();
      const drums = field(page, "perc_main");
      await drums.getByRole("button", { name: "grid" }).click();
      await drums.locator(".seq-opt", { hasText: /^16$/ }).click();
      await drums.getByRole("button", { name: "Bass Drum 1 step 16", exact: true }).click();
      expect(await pageWidth()).toBe(width);
      await expect(drums.locator(".seq-name", { hasText: "Bass Drum 1" })).toBeInViewport({ ratio: 1 });
      await drums.getByRole("button", { name: "Bass Drum 1 step 1", exact: true }).click();
      await drums.getByRole("button", { name: "code" }).click();
      await expect(drums.locator("input.perc-text")).toHaveValue("qr, eg, qc, eg, er, sr, sb");
    });
  }

  test("the drum grid shows the groove that plays, and a click changes one hit", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: "+ New" }).click();
    const drums = field(page, "perc_main");
    const code = async () => {
      await drums.getByRole("button", { name: "code" }).click();
      return drums.locator("input.perc-text").inputValue();
    };
    const grid = async (pattern) => {
      if (pattern) {
        await drums.getByRole("button", { name: "code" }).click();
        await drums.locator("input.perc-text").fill(pattern);
      }
      await drums.getByRole("button", { name: "grid" }).click();
    };
    const cell = (name) => drums.getByRole("button", { name, exact: true });
    const hits = () => drums.locator(".seq-cell.on").evaluateAll(
      (cells) => cells.map((el) => el.getAttribute("aria-label")));
    const size = (name) => drums.locator(".seq-opt", { hasText: new RegExp(`^${name}$`) });

    // The starting groove, quarters and eighths: three beats, at their times.
    await grid();
    const groove = ["Bass Drum 1 step 1", "Acoustic Snare step 7", "Closed Hi-Hat step 5", "Closed Hi-Hat step 11"];
    expect(await hits()).toEqual(groove);
    await expect(size("12")).toHaveClass(/on/);
    await size("8th").click(); // another view of the same groove
    expect(await hits()).toEqual(["Bass Drum 1 step 1", "Acoustic Snare step 4", "Closed Hi-Hat step 3", "Closed Hi-Hat step 6"]);
    expect(await code()).toBe("qb, eg, qc, eg");
    await grid();
    await cell("Cowbell step 3").click();
    expect(await hits()).toEqual([...groove, "Cowbell step 3"]);
    expect(await code()).toBe("eb, ex, eg, qc, eg");

    // Accents, chances and drums without a row of their own stay as they were.
    await grid("eb, er, ec[vel+10,prob0.5]z, eg");
    await expect(size("8th")).toBeEnabled();
    await expect(cell("Maracas step 5")).toHaveClass(/on/);
    await cell("Closed Hi-Hat step 1").click();
    expect(await code()).toBe("ebg, er, ec[vel+10,prob0.5]z, eg");
    await grid();
    await cell("Acoustic Snare step 5").click(); // off
    expect(await code()).toBe("ebg, er, ez, eg");

    // Too fine for eighths; longer and shorter; nothing it can't read is touched.
    await grid("sb, sg, sc, sg");
    await expect(size("8th")).toBeDisabled();
    await size("8").click();
    expect(await code()).toBe("sb, sg, sc, sg, qr");
    await grid("eb, t, eg");
    await expect(drums.locator(".seq-note")).toBeVisible();
    await expect(drums.locator(".seq-cell")).toHaveCount(0);
    expect(await code()).toBe("eb, t, eg");

    // From nothing.
    await grid(" ");
    await cell("Bass Drum 1 step 1").click();
    await cell("Bass Drum 1 step 9").click();
    expect(await hits()).toEqual(["Bass Drum 1 step 1", "Bass Drum 1 step 9"]);
  });

  test("a drum pattern in triplets: thirds in the chips and the take, and the grid leaves it as written", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: "+ New" }).click();
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe("");
    const before = await player(page).evaluate((el) => el.src);
    const drums = field(page, "perc_main");
    const triplets = "[eb,eb,eb]=q, qc";
    await drums.getByRole("button", { name: "code", exact: true }).click();
    await drums.locator("input.perc-text").fill(triplets);
    await drums.locator("input.perc-text").press("Enter");
    await expect(drums.locator(".pchip .dur")).toHaveText(["1/3", "1/3", "1/3", "q"]);

    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(before);
    const beats = await player(page).evaluate((el) => el.notes.filter((n) => n.drum)
      .map((n) => n.start * el.bpm / 60).sort((a, b) => a - b).slice(0, 4));
    [0, 1 / 3, 2 / 3, 1].forEach((at, i) => expect(beats[i]).toBeCloseTo(at, 2));

    // The grid would write it back as plain steps: it shows it, and leaves it.
    await drums.getByRole("button", { name: "grid" }).click();
    await expect(drums.locator(".seq-written code")).toHaveText(triplets);
    await expect(drums.locator(".seq-note")).toContainText("can't draw");
    await expect(drums.locator(".seq-cell")).toHaveCount(0);
    await drums.getByRole("button", { name: "code" }).click();
    await expect(drums.locator("input.perc-text")).toHaveValue(triplets);
    await noWarning(page);
  });

  test("the drum fields suggest the percussion library, and name drums as the drum map does", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: "+ New" }).click();
    const options = (f) => f.locator("datalist option").evaluateAll(
      (els) => els.map((el) => [el.value, el.label]));

    // The library's own patterns: a groove's main loops for the main field, its
    // interrupters for an interrupter.
    // The pattern opens on the grid; its suggestions are for typing, in code.
    await field(page, "perc_main").getByRole("button", { name: "code", exact: true }).click();
    const main = await options(field(page, "perc_main"));
    expect(main).toContainEqual(["ebg,eg,ecg,eg,ebg,eg,ecg,eg", "rock:4/4:med"]);
    expect(main.map(([v]) => v)).not.toContain("qb, qc, qb, qc"); // the old list's
    const motif = await options(field(page, "perc_interrupters"));
    expect(motif).toContainEqual(["sg,sg,sbg,sg,scg,sg,sg,sg", "rock:4/4:med"]);

    const drums = field(page, "perc_main");
    await drums.getByRole("button", { name: "grid" }).click();
    await expect(drums.locator(".seq-name")).toHaveText([
      "Bass Drum 1", "Acoustic Snare", "Closed Hi-Hat", "Open Hi-Hat",
      "Hand Clap", "Ride Cymbal 1", "Low Tom", "Cowbell"]);
    // A name fits its column.
    for (const name of await drums.locator(".seq-name").all()) {
      expect(await name.evaluate((el) => el.scrollWidth <= el.clientWidth), await name.textContent()).toBe(true);
    }
  });

  test("the syntax links open the grammar on this site's docs", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: "+ New" }).click();
    const grammar = new URL("/docs/reference/token-grammar/", page.url()).href;
    const lands = (link) => link.evaluate((a) => a.href);
    expect(await lands(field(page, "keys").getByRole("link", { name: /syntax/ })))
      .toBe(`${grammar}#1-chord-tokens-keys`);
    expect(await lands(field(page, "perc_main").getByRole("link", { name: /syntax/ })))
      .toBe(`${grammar}#2-percussion-tokens-perc-main-perc-interrupters-chord-interrupters`);
  });

  /** The chord editor's build mode on `chart`: its cards, and a way to choose in a card's popup. */
  async function buildMode(page, chart) {
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: "+ New" }).click();
    const keys = field(page, "keys");
    await keys.locator("textarea").fill(chart);
    await keys.getByRole("button", { name: "build" }).click();
    const card = (n) => keys.locator(".cc-card:not(.cc-group)").nth(n);
    const choose = async (inCard, chip, name) => {
      await inCard.getByRole("button", { name: new RegExp(`^${chip}`) }).click();
      const sheet = page.locator(".cc-sheet");
      await sheet.locator(".cc-pick, .cc-recipe-btn", { has: page.getByText(name, { exact: true }) }).first().click();
      await expect(sheet).toHaveCount(0);
    };
    const code = async () => {
      await keys.getByRole("button", { name: "code" }).click();
      const text = await keys.locator("textarea").inputValue();
      await keys.getByRole("button", { name: "build" }).click();
      return text;
    };
    return { keys, card, choose, code };
  }

  test("the chord editor: a chord with a bass note has a quality", async ({ page }) => {
    const { keys, card, choose, code } = await buildMode(page, "C, F::min7/Eb");
    await choose(card(0), "Bass", "G");
    await expect(card(0).getByRole("button", { name: /^Quality/ })).toContainText("maj");
    await choose(card(1), "Quality", "(bare)"); // nothing to put a bass under
    await expect(card(1).getByRole("button", { name: /^Bass/ })).toContainText("—");
    await expect(keys.locator(".cchip")).toHaveText(["Cmaj/G", "F"]);
    await expect(card(0).locator(".cc-label")).toHaveText("Cmaj/G");
    await expect(keys.locator(".harm-err")).toHaveCount(0);
    expect(await code()).toBe("C::maj/G, F");
  });

  test("the chord editor keeps a bare minor root bare: Am stays Am", async ({ page }) => {
    const { keys, card, choose, code } = await buildMode(page, "C, Am, F::min7");
    await expect(card(1).getByRole("button", { name: /^Quality/ })).toContainText("minor");
    await expect(card(1).locator(".cc-label")).toHaveText("Am");
    await choose(card(2), "Quality", "maj7"); // touching another chord leaves it alone
    expect(await code()).toBe("C, Am, F::maj7");
    await choose(card(0), "Quality", "(bare minor)");
    await choose(card(1), "Quality", "(bare)");
    expect(await code()).toBe("Cm, A, F::maj7");
    await expect(keys.locator(".harm-err")).toHaveCount(0);
  });

  test("the chord editor: cards for groups, inversions, repeats and tokens it can't place", async ({ page }) => {
    const { keys, card, choose, code } = await buildMode(page, "[A, G]*2, C, Xq");
    const group = keys.locator(".cc-group");
    await expect(group).toHaveCount(1);
    await expect(keys.locator(".cc-raw input")).toHaveValue("Xq");
    await keys.locator(".cc-raw").getByRole("button", { name: "Remove token" }).click();

    await card(0).getByRole("button", { name: "1", exact: true }).click(); // A, first inversion
    await group.getByRole("button", { name: "More ×" }).first().click();
    await choose(card(2), "Quality", "maj7");
    await card(2).getByRole("button", { name: "More ×" }).click();
    expect(await code()).toBe("[A:1:maj, G]*3, C::maj7*2");

    // A group keeps its count at ×1; emptied, it's gone.
    await group.getByRole("button", { name: "Fewer ×" }).first().click();
    await group.getByRole("button", { name: "Fewer ×" }).first().click();
    await expect(group.getByRole("button", { name: "Fewer ×" }).first()).toBeDisabled();
    expect(await code()).toBe("[A:1:maj, G]*1, C::maj7*2");
    await group.getByRole("button", { name: "Remove chord" }).first().click();
    await group.getByRole("button", { name: "Remove chord" }).first().click();
    await expect(group).toHaveCount(0);

    await keys.getByRole("button", { name: "+ group" }).click();
    await keys.getByRole("button", { name: "+ chord", exact: true }).click();
    await card(0).getByRole("button", { name: "Move chord later" }).click();
    expect(await code()).toBe("[C::maj7]*2, C::maj7*2, C::maj7");
  });

  test("the chord editor: a tap whose sounds don't load says so, and the next one plays", async ({ page }) => {
    let serve = false;
    await page.context().route(FONT, (route) => (serve ? route.continue()
      : route.fulfill({ status: 203, body: "not a sound" })));
    const { keys, card } = await buildMode(page, "D::7/C");
    await expect(card(0).locator(".cc-label")).toHaveText("D7/C");
    await card(0).getByRole("button", { name: "Play chord" }).click();
    await expect(keys.getByRole("alert")).toHaveText(/sounds didn't load/);

    serve = true;
    await card(0).getByRole("button", { name: "Play chord" }).click();
    await expect(keys.getByRole("alert")).toHaveCount(0);
    await expect.poll(() => page.locator("song-player[hidden]").last().evaluate((el) => el.playing),
      { timeout: 60_000 }).toBe(true);
  });

  test("the chord editor: a tapped card plays as the patch voices it", async ({ page }) => {
    const { keys, card } = await buildMode(page, "D::7/C*4, [A, G]*2");
    await page.evaluate(() => {
      window.asked = [];
      const send = window.fetch;
      window.fetch = (url, init) => {
        const { spec } = String(url).endsWith("/api/generate") ? JSON.parse(init.body) : {};
        if (spec && !("perc_main" in spec)) window.asked.push(spec); // not the take itself
        return send(url, init);
      };
    });
    const asked = () => page.evaluate(() => window.asked);

    await expect(card(0).locator(".cc-label")).toHaveText("D7/C");
    await card(0).getByRole("button", { name: "Play chord" }).click();
    await expect.poll(asked).toHaveLength(1);
    expect((await asked())[0]).toMatchObject(
      { keys: "D::7/C", chord_len: "h", seconds: 1, bpm: 120, voicing: "satb", instrument: "epiano" });
    // Its own player has the engine's four voices, once: D7 over C, with its D.
    const struck = () => page.locator("song-player[hidden]").last().evaluate((el) => el.notes.map((n) => n.pitch).sort((a, b) => a - b));
    await expect.poll(struck).toEqual([48, 54, 62, 69]);

    await keys.locator(".cc-group").getByRole("button", { name: "Play group once" }).click();
    await expect.poll(asked).toHaveLength(2);
    expect((await asked())[1]).toMatchObject({ keys: "A, G", seconds: 2 });
    await expect(keys.locator(".harm-err")).toHaveCount(0);
  });

  test("progressions saved in ChordBuilder come into the library once", async ({ page }) => {
    await bootWith(page, { songs: {}, presets: { mine: { title: "Night Drive", spec: { keys: "E::min7" } } } });
    // ChordBuilder's list goes in while no instrument is open: one still finishing its boot
    // would copy it, and show the message, just before it's navigated away.
    await page.goto("/");
    await page.evaluate(() => localStorage.setItem("chords_library_v1", JSON.stringify([
      { name: "night-drive", title: "Night Drive", tags: ["slow", "dark"], keys: "A::min9, F::maj7",
        modes: ["sustain", "arpeggio"], tempo: 84, saved: "2026-11-02T10:00:00Z" },
      { name: "vamp", title: "Vamp", tags: [], keys: "D::min7*2, [G::7, C::maj7]*1", modes: [], tempo: null },
    ])));
    await bootApp(page, "/app/");
    await expect(page.getByText("2 progressions saved in ChordBuilder are in your Library now.")).toBeVisible();

    await page.locator(".tabbar .tab", { hasText: "Library" }).click();
    const row = (title) => page.locator(".lib-row", { has: page.getByText(title, { exact: true }) });
    await expect(row("Night Drive")).toHaveCount(1); // the preset that had the title first, untouched
    await expect(row("Night Drive (ChordBuilder)")).toContainText("From ChordBuilder. Tags: slow, dark.");
    await expect(row("Vamp")).toHaveCount(1);

    // A copy plays its chords at its tempo, and the rest at home.
    await row("Night Drive (ChordBuilder)").click();
    const spec = () => page.evaluate(async () => {
      const presets = (await (await fetch("/api/presets")).json()).presets;
      const name = presets.find((p) => p.title === "Night Drive (ChordBuilder)").name;
      return (await (await fetch(`/api/presets/${name}`)).json()).spec;
    });
    expect(await spec()).toEqual({ keys: "A::min9, F::maj7", bpm: 84 });
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
    await expect(control(page, "keys").locator("textarea"))
      .toHaveValue("A::min9, F::maj7");

    // Once: opening again copies nothing, and ChordBuilder's own list is as it was.
    await bootApp(page, "/app/");
    await page.locator(".tabbar .tab", { hasText: "Library" }).click();
    await expect(row("Vamp")).toHaveCount(1);
    await expect(page.getByText(/saved in ChordBuilder/)).toHaveCount(0);
    expect(await page.evaluate(() => JSON.parse(localStorage.getItem("chords_library_v1")).length)).toBe(2);
  });

  test("a delete or a new home that fails says so", async ({ page }) => {
    await bootWith(page, { songs: {}, presets: { mine: { title: "Mine", spec: { keys: "C::maj7" } } } });
    await openTab(page, "Library");
    const row = page.locator(".lib-row", { hasText: "Mine" });
    await page.evaluate(() => {
      const { fetch } = window;
      window.fetch = (url, init) => (["POST", "DELETE"].includes(init?.method) && url.includes("/presets/")
        ? Promise.resolve(new Response(JSON.stringify({ detail: "The storage is full." }), { status: 507 }))
        : fetch(url, init));
    });
    const error = page.locator(".toast-error");
    page.once("dialog", (d) => d.accept());
    await row.getByTitle("delete preset").click();
    await expect(error.filter({ hasText: "Couldn't delete" })).toContainText("The storage is full.");
    await expect(row).toBeVisible();
    await row.getByTitle(/set as home/).click();
    await expect(error.filter({ hasText: "Couldn't make" })).toContainText("The storage is full.");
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

  test("saving never takes the place of something else without asking", async ({ page }) => {
    await bootApp(page, "/app/");
    const name = page.getByPlaceholder("My Cool Groove");
    const dialog = page.locator(".modal-actions");
    const savePreset = async (title) => {
      await page.locator(".song-actions").getByRole("button", { name: "Save" }).click();
      await name.fill(title);
      await dialog.getByRole("button", { name: "Save" }).click();
    };
    const titles = ["Groove #1", "Groove 1", "夜", "朝"]; // alike once they're file names
    for (const title of titles) {
      await savePreset(title);
      await expect(dialog).toHaveCount(0);
    }
    await savePreset("Groove 1");
    await expect(page.locator(".modal-hint")).toContainText("already have a preset called “Groove 1”");
    await dialog.getByRole("button", { name: "Replace" }).click();
    await expect(dialog).toHaveCount(0);
    await openTab(page, "Library");
    const presets = page.locator(".lib-folder", { hasText: "Presets" });
    for (const title of titles) {
      await expect(presets.locator(".lib-row-title").getByText(title, { exact: true })).toHaveCount(1);
    }

    // Two new songs, both "Untitled song".
    const questions = [];
    page.on("dialog", (d) => { questions.push(d.message()); d.dismiss(); });
    const saveSong = () => page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    const message = page.locator(".song-savemsg");
    await page.getByRole("button", { name: "+ New" }).click();
    await openTab(page, "Song");
    await saveSong();
    await expect(message).toContainText("saved as “Untitled song”");
    await page.locator(".song-tempo input").fill("99");
    await saveSong(); // the same song: no question
    await expect.poll(() => tempo(page)).toBe(99);
    expect(questions).toEqual([]);
    await page.getByRole("button", { name: "+ New" }).click();
    await openTab(page, "Song");
    await saveSong(); // another one
    await expect(message).toContainText("not saved");
    expect(questions).toEqual(["You already have a song called “Untitled song”. Replace it?"]);
  });

  test("unsaved changes are dropped only if you say so", async ({ page }) => {
    await bootWith(page);
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    const questions = [];
    let answer = false;
    page.on("dialog", (d) => { questions.push(d.message()); if (answer) d.accept(); else d.dismiss(); });
    const current = page.locator(".song-current");
    const load = (title) => openFromLibrary(page, title);

    await page.getByRole("button", { name: /new take/i }).click(); // nothing to save
    await load("First Tune");
    await expect(current).toContainText("First Tune");
    expect(questions).toEqual([]);

    await openTab(page, "Song"); // an edit to the song
    await page.locator(".song-title-input").fill("Tune, Mine");
    await load("Second Tune");
    await expect.poll(() => questions.length).toBe(1);
    expect(questions[0]).toContain("“Tune, Mine” aren't saved");
    await expect(current).toContainText("First Tune");
    await openTab(page, "Song");
    await expect(page.locator(".song-title-input")).toHaveValue("Tune, Mine");
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toContainText("Tune, Mine");
    await load("Second Tune"); // it's saved now
    await expect(current).toContainText("Second Tune");
    expect(questions).toHaveLength(1);

    await openTab(page, "Editor"); // a control
    const order = control(page, "chords_order");
    await order.getByRole("button", { name: "random", exact: true }).click();
    await page.getByRole("button", { name: "+ New" }).click();
    await expect.poll(() => questions.length).toBe(2);
    await expect(current).toContainText("Second Tune");
    answer = true;
    await page.getByRole("button", { name: "+ New" }).click();
    await expect(current).toHaveText("untitled");
  });

  test("closing or reloading the page asks about unsaved changes", async ({ page }) => {
    const asked = [];
    let leave = false;
    page.on("dialog", (d) => { asked.push(d.type()); if (leave) d.accept(); else d.dismiss(); });
    const current = page.locator(".song-current");

    await bootApp(page, "/app/");
    await expect(current).toHaveText("untitled");
    await page.getByRole("button", { name: /new take/i }).click(); // nothing to save
    await bootApp(page, "/app/");
    await expect(current).toHaveText("untitled");
    expect(asked).toEqual([]);

    await openTab(page, "Song"); // an edit to a song
    const title = page.locator(".song-title-input");
    await title.fill("Mine");
    await page.close({ runBeforeUnload: true });
    await expect.poll(() => asked).toEqual(["beforeunload"]);
    await expect(title).toHaveValue("Mine"); // stayed
    await page.locator(".song-toolbar").getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toContainText("Mine");
    await expect(current).toHaveText("Mine");
    await bootApp(page, "/app/"); // it's saved now
    await expect(current).toHaveText("untitled");
    expect(asked).toHaveLength(1);

    // Chords still being typed count, though they play once you leave the field.
    await page.getByRole("button", { name: "+ New" }).click();
    const chords = field(page, "keys").locator("textarea");
    await chords.fill("C::maj7, F::maj7");
    await page.close({ runBeforeUnload: true });
    await expect.poll(() => asked).toHaveLength(2);
    await expect(chords).toHaveValue("C::maj7, F::maj7");
    leave = true;
    await page.reload();
    expect(asked).toHaveLength(3);
    await expect(current).toHaveText("untitled");
  });

  test("tabs open at the same time keep each other's presets and songs", async ({ page, context }) => {
    const request = (tab, path, method = "GET", body = undefined) =>
      tab.evaluate(async ([url, options]) => {
        const res = await fetch(url, options);
        if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
        return res.json();
      }, [path, { method, body: body && JSON.stringify(body),
                  headers: { "content-type": "application/json" } }]);
    const savePreset = (tab, name) =>
      request(tab, `/api/presets/${name}`, "POST", { spec: { keys: "C::maj7" } });
    const saved = async (tab) => [
      ...(await request(tab, "/api/presets")).presets.map((p) => p.name),
      ...(await request(tab, "/api/songs")).songs.map((s) => s.name),
    ].filter((name) => name.startsWith("tab-"));

    const other = await context.newPage();
    await bootApp(page, "/app/");
    await bootApp(other, "/app/");

    // Saved after the other tabs started, and at the same moment in two.
    await request(page, "/api/songs/tab-song", "POST",
      { song: { title: "Tab song", sections: [{ name: "A", keys: "C::maj7" }] } });
    await Promise.all([savePreset(page, "tab-one"), savePreset(other, "tab-two")]);
    expect((await saved(page)).sort()).toEqual(["tab-one", "tab-song", "tab-two"]);

    // Playing in one tab loses nothing.
    await request(other, "/api/generate", "POST", { spec: { keys: "C::maj7", seconds: 4 } });
    // Deleted in one tab is deleted in all of them.
    await request(other, "/api/presets/tab-one", "DELETE");
    for (const tab of [page, other]) {
      expect((await saved(tab)).sort()).toEqual(["tab-song", "tab-two"]);
    }
    await bootApp(page, "/app/"); // and it's all still there later
    expect((await saved(page)).sort()).toEqual(["tab-song", "tab-two"]);
  });

  test("a preset or a song opens the same whatever was open before", async ({ page }) => {
    // One is a preset from before most of the controls: it doesn't mention them.
    await bootWith(page, { presets: {
      early: { title: "Early Groove", spec: { keys: "C::maj7", seconds: 4 } } } });
    const controls = async () => {
      const downloading = page.waitForEvent("download");
      await page.getByRole("button", { name: /Export/ }).click();
      return JSON.parse(await readFile(await (await downloading).path(), "utf8")).controls;
    };
    const open = async (title) => {
      await openFromLibrary(page, title);
      await expect(page.locator(".toast-success", { hasText: `Loaded: ${title}` }).last()).toBeVisible();
      return controls();
    };
    const presetFirst = await open("Early Groove");
    const songFirst = await open("First Tune");

    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "busy.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "Busy", controls: {
        keys: "F::7", seconds: 4, swing: 0.5, no_perc: true, bass_lock_kick: true,
        perc_pocket: "c:0.1", seed: 7, velocity_mode_chords: "random",
      } })),
    });
    await expect(page.locator(".song-current")).toContainText("Busy");
    expect((await controls()).seed).toBe(7);
    expect(await open("Early Groove")).toEqual(presetFirst);
    expect(presetFirst).toMatchObject({ keys: "C::maj7", swing: 0, no_perc: false });
    expect(await open("First Tune")).toEqual(songFirst);
  });

  test("an imported settings file plays what's in it: a groove, or the song it came from", async ({ page }) => {
    await bootWith(page);
    await openFromLibrary(page, "First Tune");
    await expect(page.locator(".song-current")).toContainText("First Tune");
    await expect.poll(() => tempo(page)).toBe(148);
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    const length = () => player(page).evaluate((el) => Math.round(el.seconds));
    const songLength = await length();
    const importFile = (path) => page.locator(".song-actions input[type=file]").setInputFiles(path);

    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: /Export/ }).click();
    const exported = await (await downloading).path();
    const { controls } = JSON.parse(await readFile(exported, "utf8"));
    expect(controls.song).toBe("songs/user/first-tune.yml"); // nothing tied to this machine

    await importFile({
      name: "groove.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "Groove", controls: { keys: "C::maj7", seconds: 8 } })),
    });
    await expect(page.locator(".song-current")).toContainText("Groove");
    await expect.poll(length).toBeLessThan(10);

    await importFile({
      name: "song.json", mimeType: "application/json", buffer: await readFile(exported),
    });
    await expect.poll(length).toBe(songLength);
  });

  test("a section's beats show in the Song tab, and grey out the × they overrule", async ({ page }) => {
    await bootApp(page, "/app/");
    const length = () => player(page).evaluate((el) => Math.round(el.seconds * 10) / 10);
    const src = () => player(page).evaluate((el) => el.src);
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    const home = await src();
    await openFromLibrary(page, "Home and away");
    await expect.poll(src).not.toBe(home); // the song's own take
    const playEdit = async () => {
      const before = await src();
      await page.getByRole("button", { name: /Generate & Play/ }).click();
      await expect.poll(src).not.toBe(before);
    };
    const seconds = await length();
    await openTab(page, "Song");
    const first = page.locator(".song-section").first(); // "home", eight beats at 120
    const times = first.locator("label.song-inline-num", { hasText: "×" });

    // × does nothing while the section sets its beats.
    await times.locator("input").fill("3");
    await playEdit();
    expect(await length()).toBe(seconds);

    await openTab(page, "Song");
    const beats = first.locator(".song-section-beats input");
    await expect(beats).toHaveValue("8");
    await expect(times).toHaveClass(/\bidle\b/);
    await expect(times).toHaveAttribute("title", "Does nothing while beats is set.");
    await beats.fill("16");
    await playEdit();
    expect(await length()).toBe(seconds + 4); // eight more beats

    await openTab(page, "Song");
    await beats.fill("");
    await expect(times).not.toHaveClass(/\bidle\b/);
  });

  test("a song written with blocks and form opens as its sections, says so, and saves", async ({ page }) => {
    await bootApp(page, "/app/");
    const song = [
      "title: Form Song", "tempo: 100",
      "blocks:", "  verse: {keys: 'A::min7, D::7', beats: 8}", "  chorus: {keys: 'F::maj7, G::7', beats: 8}",
      "form: [verse, chorus, {verse: {tempo: 130}}]", ""].join("\n");
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "form.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "Form Song", controls: { song_yaml: song, bpm: 100 } })),
    });
    await page.locator(".tabbar .tab", { hasText: "Song" }).click();
    const names = page.locator(".song-section-name");
    await expect(names).toHaveCount(3);
    expect(await names.evaluateAll((all) => all.map((el) => el.value))).toEqual(["verse", "chorus", "verse-2"]);
    const line = page.locator(".song-written-out");
    await expect(line).toHaveText("Written with blocks and form: shown, and saved, as its sections.");
    await page.getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “Form Song”");
    await expect(line).toHaveCount(0);
  });

  const importFile = (page, name, text) => page.locator(".song-actions input[type=file]").setInputFiles({
    name, mimeType: "application/x-yaml", buffer: Buffer.from(text) });

  test("a song file opens through Import: it plays, shows its sections and the SoundFont it asked for, and saves", async ({ page }) => {
    await bootApp(page, "/app/");
    await importFile(page, "file-song.yml", [
      "title: File Song", "tempo: 100", "soundfont: /Users/someone/SoundFonts/Their Font.sf2",
      "blocks:", "  verse: {keys: 'A::min7, D::7', beats: 8}", "  chorus: {keys: 'F::maj7, G::7', beats: 8}",
      "form: [verse, chorus, verse]", ""].join("\n"));
    await expect(page.locator(".song-current")).toHaveText("File Song");
    await expect.poll(() => player(page).evaluate((el) => Math.round(el.bpm))).toBe(100);
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);

    await openTab(page, "Song");
    await expect(page.locator(".song-section-name")).toHaveCount(3);
    await expect(page.locator(".song-plays").first()).toHaveText("Playing on the Listen tab.");
    await expect(page.locator(".song-written-out")).toBeVisible();
    await expect(page.locator(".song-own-soundfont")).toHaveText(
      "This song asks for the SoundFont Their Font.sf2: the instrument plays its own, chosen in the top bar.");
    await page.getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “File Song”");
    await openTab(page, "Library");
    await expect(page.locator(".library-page", { hasText: "File Song" })).toBeVisible();
  });

  test("a song file with a mistake says where and what, as the command line does, and changes nothing", async ({ page }) => {
    await bootApp(page, "/app/");
    const before = await page.locator(".song-current").textContent();
    await importFile(page, "typo.yml", "title: Typo\nsections:\n  - {name: A, keys: 'A::mni9'}\n");
    await expect(page.locator(".toast-error")).toContainText(
      "Section 'A': keys: Unknown chord recipe 'mni9' in token 'A::mni9'. Did you mean 'min9'?");
    await importFile(page, "broken.yml", "title: Broken\nsections: [\n");
    await expect(page.locator(".toast-error").last()).toContainText("isn't valid YAML: line 3");
    await importFile(page, "old.yml", "title: Old\nsections:\n  - {name: A, keys: 'C::maj7', bars: 2}\n");
    await expect(page.locator(".toast-error").last()).toContainText(
      "Section 'A': bars is gone: lengths are in beats. Write beats: 8.");
    await expect(page.locator(".song-current")).toHaveText(before);
  });

  test("a song file with no title, or ending .yaml, opens under its file's name", async ({ page }) => {
    await bootApp(page, "/app/");
    await importFile(page, "night-drive.yaml", "sections:\n  - {name: A, keys: 'C::maj7', beats: 4}\n");
    await expect(page.locator(".song-current")).toHaveText("night-drive");
    await openTab(page, "Song");
    await expect(page.locator(".song-title-input")).toHaveValue("night-drive");
  });

  test("a song with layers plays them, lists them on the Song tab, and keeps them through edits and ⤓ .yml", async ({ page }) => {
    await bootApp(page, "/app/");
    await importFile(page, "layers.yml", [
      "title: Layers", "tempo: 100",
      "sections:", "  - {name: A, keys: 'A::min7, D::7', beats: 8}", "  - {name: B, keys: 'F::maj7, G::7', beats: 8}",
      "layers:",
      "  - {name: bells, instrument: vibraphone, steps: [{beats: 3}, {beats: 40, melody: 'q1 e3 e5 h2'}]}",
      "  - {name: hand drum, steps: [{beats: 12, perc: {main: 'eb,er,ew,ew,er'}}]}", ""].join("\n"));
    await expect(page.locator(".song-current")).toHaveText("Layers");
    // the song's own take, not the one playing before it
    await expect.poll(() => player(page).evaluate((el) => el.notes.filter((n) => n.channel === 5).length))
      .toBeGreaterThan(10);
    const played = await player(page).evaluate((el) => ({
      bells: el.notes.filter((n) => n.channel === 5).length,
      drums: el.notes.filter((n) => n.drum).length,
      firstBell: Math.min(...el.notes.filter((n) => n.channel === 5).map((n) => n.start)),
    }));
    expect(played.bells).toBeGreaterThan(10);   // through both sections
    expect(played.drums).toBeGreaterThan(10);   // the sections have none: these are the layer's
    expect(played.firstBell).toBeCloseTo(1.8, 1); // after its 3-beat silence, at 100 bpm
    await expect(page.locator(".stem", { hasText: "bells" })).toBeVisible();
    await expect(page.locator(".stem", { hasText: "hand drum" })).toBeVisible();

    await openTab(page, "Song");
    const rows = page.locator(".song-layer");
    await expect(rows).toHaveCount(2);
    expect(await rows.evaluateAll((all) => all.map((row) => row.innerText.replace(/\s+/g, " ")))).toEqual(
      ["bells vibraphone 43 beats", "hand drum drums 12 beats"]);
    await expect(page.locator(".song-layers .song-plays")).toHaveText(
      "Edited in the song file. Changes here, Save song and ⤓ .yml keep them as they are.");

    // A section edited and played: the layers stay, in the file it writes.
    await page.locator(".song-section-name").first().fill("Intro");
    const before = await player(page).evaluate((el) => el.src);
    await page.getByRole("button", { name: "▸ Generate & Play" }).click();
    await page.waitForFunction((old) => document.querySelector("song-player").src !== old, before);
    await expect(page.locator(".tabbar .tab.on")).toContainText("Listen"); // it goes there to play
    await openTab(page, "Song");
    await expect(page.locator(".song-plays").first()).toHaveText("Playing on the Listen tab.");
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "⤓ .yml" }).click();
    const text = await readFile(await (await downloading).path(), "utf8");
    expect(text).toContain("name: Intro");
    expect(text).toMatch(/\nlayers:\n- name: bells\n  instrument: vibraphone\n/);
    expect(text).toContain("- name: hand drum\n");
  });

  test("a song set going by a rule draws its form each take, shows what the take drew, and keeps the rule", async ({ page }) => {
    await bootApp(page, "/app/");
    await importFile(page, "rule.yml", [
      "title: Rule Song", "tempo: 120",
      "blocks:",
      "  a: {keys: 'A::min7', beats: 4}", "  b: {keys: 'D::min7', beats: 4}", "  c: {keys: 'E::min7', beats: 4}",
      "  d: {keys: 'C::maj7', melody: 'e1 e2 e3', process: {on: melody, kind: add}}",
      "form: [{shuffle: [a, b, c]}, d]", ""].join("\n"));
    await expect(page.locator(".song-current")).toHaveText("Rule Song");
    await expect.poll(() => playerNotes(page)).toBeGreaterThan(0);
    await expect.poll(() => player(page).evaluate((el) => Math.round(el.seconds * 2))).toBe(15); // 15 beats

    await openTab(page, "Song");
    await expect(page.locator(".song-by-rule")).toHaveText(
      "Set going by a rule: each take draws its form; edit the rule in the file.");
    await expect(page.locator(".song-section")).toHaveCount(0); // nothing to edit
    await expect(page.getByRole("button", { name: "+ Add section" })).toHaveCount(0);
    const rows = page.locator(".song-take .song-layer");
    const drawn = () => rows.evaluateAll((all) => all.map((row) => row.innerText.replace(/\s+/g, " ")));
    await expect(rows).toHaveCount(4);
    const first = await drawn();
    expect([...first.slice(0, 3)].sort()).toEqual(["a 4 beats A::min7", "b 4 beats D::min7", "c 4 beats E::min7"]);
    expect(first[3]).toBe("d 3 beats C::maj7"); // the process's one run: 1, 2, then 3 eighths

    // A new take draws again (one in six draws the same order, so try a few).
    let again = first;
    for (let i = 0; i < 8 && again.join() === first.join(); i += 1) {
      const before = await player(page).evaluate((el) => el.src);
      await page.getByRole("button", { name: "⚄ new take" }).click();
      await page.waitForFunction((old) => document.querySelector("song-player").src !== old, before);
      await openTab(page, "Song");
      again = await drawn();
    }
    expect(again).not.toEqual(first);

    // An edit, played, then saved and written out: the rule stays a rule.
    await page.locator(".song-title-input").fill("Rule Song, kept");
    const before = await player(page).evaluate((el) => el.src);
    await page.getByRole("button", { name: "▸ Generate & Play" }).click();
    await page.waitForFunction((old) => document.querySelector("song-player").src !== old, before);
    await openTab(page, "Song");
    await expect(page.locator(".song-by-rule")).toBeVisible();
    await page.getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “Rule Song, kept”");
    await expect(page.locator(".song-by-rule")).toBeVisible();
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "⤓ .yml" }).click();
    const text = await readFile(await (await downloading).path(), "utf8");
    expect(text).toMatch(/\nform:\n- shuffle:\n  - a\n  - b\n  - c\n- d\n/);
    expect(text).toContain("process:\n      'on': melody\n      kind: add");
    expect(text).not.toContain("sections:");
  });

  test("a section with a process says so, and an edit keeps it", async ({ page }) => {
    await bootApp(page, "/app/");
    await importFile(page, "process.yml", [
      "title: Process Song", "tempo: 120",
      "sections:", "  - {name: grow, keys: 'C::maj7', melody: 'e1 e2 e3 e4', process: {on: melody, kind: add, back: true}}",
      ""].join("\n"));
    await expect(page.locator(".song-current")).toHaveText("Process Song");
    await expect.poll(() => player(page).evaluate((el) => Math.round(el.seconds * 2))).toBe(8); // 1+2+3+4+3+2+1 eighths
    await openTab(page, "Song");
    await expect(page.locator(".song-process")).toHaveText(
      "Its melody changes each pass, by add: edit the process in the song file.");
    await page.locator(".song-section-name").first().fill("growing");
    const before = await player(page).evaluate((el) => el.src);
    await page.getByRole("button", { name: "▸ Generate & Play" }).click();
    await page.waitForFunction((old) => document.querySelector("song-player").src !== old, before);
    await expect.poll(() => player(page).evaluate((el) => Math.round(el.seconds * 2))).toBe(8);
    const downloading = page.waitForEvent("download");
    await openTab(page, "Song");
    await page.getByRole("button", { name: "⤓ .yml" }).click();
    const text = await readFile(await (await downloading).path(), "utf8");
    expect(text).toContain("name: growing");
    expect(text).toContain("process:\n    'on': melody\n    kind: add\n    back: true");
  });

  test("layers set going by a rule play, say their length is drawn, and keep their cells through ⤓ .yml", async ({ page }) => {
    await bootApp(page, "/app/");
    const cells = "{c1: {beats: 1, melody: 'e1 e3'}, c2: {beats: 1.5, melody: 'e1 e3 e4'}}";
    const steps = "[{c1: {times: '2:8'}}, {c2: {times: '2:8'}}]";
    await importFile(page, "cells.yml", [
      "title: Cells", "tempo: 120",
      `layers:`,
      `  - {name: one, instrument: marimba, cells: ${cells}, steps: ${steps}}`,
      `  - {name: two, instrument: vibraphone, cells: ${cells}, steps: ${steps}}`,
      `  - {name: three, instrument: celesta, steps: [{melody: 'e1 e2 e3', process: {on: melody, kind: add}}]}`,
      ""].join("\n"));
    await expect(page.locator(".song-current")).toHaveText("Cells");
    await expect.poll(() => player(page).evaluate((el) => new Set(el.notes.map((n) => n.channel)).size)).toBe(3);
    await openTab(page, "Song");
    const rows = page.locator(".song-layer");
    expect(await rows.evaluateAll((all) => all.map((row) => row.innerText.replace(/\s+/g, " ")))).toEqual(
      ["one marimba drawn each take", "two vibraphone drawn each take", "three celesta as long as its processes run"]);
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "⤓ .yml" }).click();
    const text = await readFile(await (await downloading).path(), "utf8");
    expect(text).toContain("  cells:\n    c1:\n      beats: 1\n");
    expect(text).toContain("  - c1:\n      times: '2:8'\n");
  });

  test("a song of only layers opens, plays as long as its longest, and saves", async ({ page }) => {
    await bootApp(page, "/app/");
    await importFile(page, "phase.yml", [
      "title: Phase", "tempo: 120",
      "layers:",
      "  - {name: one, instrument: marimba, steps: [{beats: 24, melody: 'e1 e3 e5 e3 e2 e1'}]}",
      "  - {name: two, instrument: marimba, steps: [{beats: 30, melody: 'e1 e3 e5 e3 e2 e1 tr'}]}", ""].join("\n"));
    await expect(page.locator(".song-current")).toHaveText("Phase");
    await expect.poll(() => player(page).evaluate((el) => Math.round(el.seconds))).toBe(15); // 30 beats at 120
    expect(await player(page).evaluate((el) => [...new Set(el.notes.map((n) => n.channel))].sort()))
      .toEqual([5, 6]);
    await openTab(page, "Song");
    await expect(page.locator(".song-section")).toHaveCount(0);
    await expect(page.locator(".song-layer")).toHaveCount(2);
    await page.getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “Phase”");
  });

  test("a song leaves as a .yml as it plays, the rack's changes in it, and comes back the same take", async ({ page }) => {
    await bootApp(page, "/app/");
    const takeBytes = () => player(page).evaluate(async (el) =>
      Array.from(new Uint8Array(await (await fetch(el.src)).arrayBuffer())).join(","));
    await openTab(page, "Song");
    await expect(page.getByRole("button", { name: "⤓ .yml" })).toBeDisabled(); // a groove plays

    // A song file, played with the tempo and the bass's sound changed on the rack.
    const song = ["title: Out and Back", "tempo: 100", "sections:",
      "  - {name: A, keys: 'A::min7, D::7', beats: 8}", "  - {name: B, keys: 'F::maj7, G::7', beats: 8, tempo: 120}", ""].join("\n");
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "out.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({ name: "Out and Back",
        controls: { song_yaml: song, bpm: 80, voice_instrument: ["bass=organ"] } })),
    });
    await expect.poll(() => player(page).evaluate((el) => Math.round(el.bpm))).toBe(80);
    const heard = await takeBytes();

    await openTab(page, "Song");
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "⤓ .yml" }).click();
    const file = await downloading;
    expect(file.suggestedFilename()).toBe("out-and-back.yml");
    const text = await readFile(await file.path(), "utf8");
    expect(text).toMatch(/^# This take: venv\/bin\/python music_generator\.py --song out-and-back\.yml --seed \d+ /m);
    expect(text).toContain("\ntempo: 80\n");
    expect(text).toContain("tempo: 96"); // B's own tempo, slowed with the song
    expect(text).toContain("\n  voices:\n    bass: organ\n");
    expect(text.indexOf("\ndefaults:\n")).toBeLessThan(text.indexOf("\nsections:\n"));
    await expect(page.locator(".song-savemsg")).toHaveText("wrote out-and-back.yml");

    // Opened again, it plays the same take.
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "out-and-back.yml", mimeType: "application/x-yaml", buffer: Buffer.from(text) });
    await expect(page.locator(".toast-success").last()).toHaveText(/Opened: Out and Back/);
    await expect.poll(takeBytes).toBe(heard);
  });

  test("a .yml written while the Song tab has unplayed changes says they aren't in it", async ({ page }) => {
    await bootWith(page);
    await openFromLibrary(page, "First Tune");
    // Opened, before anything is typed: edits made first would rightly be kept, and the song refused.
    await expect(page.locator(".song-current")).toContainText("First Tune");
    await openTab(page, "Song");
    await page.locator(".song-title-input").fill("First Tune, changed");
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "⤓ .yml" }).click();
    const text = await readFile(await (await downloading).path(), "utf8");
    expect(text).not.toContain("First Tune, changed");
    await expect(page.locator(".song-savemsg")).toContainText("your changes since it last played aren't in it");
  });

  test("an out-of-range setting plays at the nearest limit, and says so", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "too-fast.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({
        name: "Too Fast", controls: { keys: "C::maj7", seconds: 4, bpm: 5000 },
      })),
    });
    await expect(page.locator(".toast-warning"))
      .toContainText("bpm: 5000 is above the maximum, using 960.");
    await expect.poll(() => player(page).evaluate(
      (el) => Math.round(el.bpm))).toBe(960);
  });

  test("a song's first section plays at its own tempo, not the song's", async ({ page }) => {
    await bootApp(page, "/app/");
    const song = ["title: Slow Start", "tempo: 120", "sections:",
      "  - {keys: 'C::maj7', tempo: 60, beats: 16, chord_length: q}", ""].join("\n");
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "slow-start.yml", mimeType: "application/x-yaml", buffer: Buffer.from(song) });
    await expect(page.locator(".toast-success").last()).toHaveText(/Opened: Slow Start/);
    await expect.poll(() => player(page).evaluate((el) => Math.round(el.bpm))).toBe(60);
    expect(await player(page).evaluate((el) => el.seconds)).toBeCloseTo(16, 1); // 16 beats at 60
  });

  test("a control that can't change the take is greyed out, says why, and can still be changed", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.locator(".song-actions input[type=file]").setInputFiles({
      name: "follow.json", mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({
        name: "Follow", controls: { keys: "C::maj7, F::maj7", seconds: 4, bass_style: "follow", bass_step: 0.25 },
      })),
    });
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
    const param = (name) => control(page, name);
    await expect(param("bass_step")).toHaveClass(/\bidle\b/);
    await expect(param("bass_step")).toHaveAttribute("title", "Does nothing while the bass style is follow.");
    await expect(param("chords_order")).toHaveAttribute("title", /^Does nothing when every chord is spelled out/);
    await expect(param("bass_style")).not.toHaveClass(/\bidle\b/);
    // Said by greying out, not by a toast.
    await expect(status(page)).toHaveText("ready");
    await noWarning(page);

    // It can still be changed, and it wakes up once what it needs is there.
    await expect(param("bass_step").locator("> fieldset")).toBeEnabled();
    await param("bass_style").locator("select").selectOption("walking");
    await expect(param("bass_step")).not.toHaveClass(/\bidle\b/);
    await expect(param("bass_step")).not.toHaveAttribute("title");
  });
});

test.describe("where ChordBuilder was", () => {
  test("/chordbuilder/ leads to the instrument's chord cards, once", async ({ page }) => {
    await page.goto("/chordbuilder/");
    await page.waitForURL(/\/app\//);
    await page.locator("#mg-engine-splash").waitFor({ state: "detached", timeout: 150_000 });
    await expect(page.locator(".tabbar .tab.on")).toContainText(/Editor/i);
    await expect.poll(() => new URL(page.url()).hash).toBe(""); // a reload opens as usual
    const keys = control(page, "keys").locator("> fieldset");
    await expect(keys.locator(".hm.on")).toHaveText("build");
    await expect(keys.getByRole("button", { name: "+ chord", exact: true })).toBeVisible();
  });

  test("an installed ChordBuilder removes itself and what it kept, and nothing else", async ({ page }) => {
    await page.goto("/");
    const left = await page.evaluate(async () => {
      const scope = new URL("chordbuilder/", location.href).href;
      for (const name of [`workbox-precache-v2-${scope}`, "chords-catalogue", "soundfonts"]) {
        await (await caches.open(name)).put("/kept", new Response("kept"));
      }
      await navigator.serviceWorker.register("chordbuilder/sw.js", { scope: "chordbuilder/" });
      // It unregisters itself while it activates.
      for (let i = 0; i < 100 && (await navigator.serviceWorker.getRegistrations()).length; i++) {
        await new Promise((resolve) => setTimeout(resolve, 100));
      }
      return { registrations: (await navigator.serviceWorker.getRegistrations()).length, caches: await caches.keys() };
    });
    expect(left).toEqual({ registrations: 0, caches: ["soundfonts"] });
  });
});

test("the instrument says what it is while the engine loads", async ({ page }) => {
  let load;
  const asked = new Promise((resolve) => { load = resolve; });
  await page.context().route("**/engine.zip", async (route) => { await asked; await route.continue(); });
  await page.goto("/app/");
  const loading = page.locator("#mg-engine-splash");
  await expect(loading.getByRole("heading", { name: "Capricorn" })).toBeVisible();
  await expect(loading).toContainText("chord progressions");
  await expect(loading.getByRole("status")).not.toBeEmpty();
  load();
  await expect(loading).toHaveCount(0);
  await expect(page.locator("#intro")).toHaveCount(0);
});

// The demos as library/demos.json lists them, in the shelf's order.
const DEMOS_FILE = new URL("../../../library/demos.json", import.meta.url);
const demos = JSON.parse(await readFile(DEMOS_FILE, "utf-8")).demos;

test.describe("the demos", () => {
  const pad = (page, title) => page.locator(".pad", { has: page.locator(".pad-title", { hasText: title }) });
  const playing = (page) => player(page).evaluate((el) => el.playing);
  const press = async (page, title) => {
    await pad(page, title).locator(".pad-play").click();
    await expect.poll(() => playing(page), { timeout: 60_000 }).toBe(true);
  };

  test("a first visit opens at home, with every demo under the player and nothing in the way", async ({ page }) => {
    await bootApp(page, "/app/");
    await expect(page.locator(".modal")).toHaveCount(0);
    await expect(page.locator(".song-current")).toHaveText("untitled");
    await expect(page.locator(".pad")).toHaveCount(demos.length);
    const grooves = demos.filter((d) => d.groove).map((d) => d.title);
    await expect(page.locator(".pad-title").first()).toHaveText(grooves[0]);
    await expect(page.locator(".pad-title").last()).toHaveText("Leaving Home");
  });

  test("one press plays a demo, the next press stops it, and another demo takes over at once", { tag: "@webkit" }, async ({ page }) => {
    await bootApp(page, "/app/");
    await press(page, "Colours");
    await expect(page.locator(".song-current")).toHaveText("Colours");
    await expect(page.locator(".pad.on .pad-title")).toHaveText(["Colours"]);
    await pad(page, "Colours").locator(".pad-play").click();
    expect(await playing(page)).toBe(false);
    await expect(page.locator(".pad.on")).toHaveCount(0);

    await press(page, "Colours");
    // The last one stops now, not when the next is in. Pressed and read in the same moment:
    // a read after a click can come seconds later under load, when the next is already playing.
    const next = pad(page, "Home and away").locator(".pad-play");
    await expect(next).toBeEnabled();
    const colours = await player(page).evaluate((el) => el.src);
    expect(await next.evaluate((button) => {
      button.click();
      const el = document.querySelector("song-player");
      return { playing: el.playing, src: el.src };
    })).toEqual({ playing: false, src: colours });
    await expect.poll(() => playing(page), { timeout: 60_000 }).toBe(true);
    await expect(page.locator(".song-current")).toHaveText("Home and away");
    await expect(page.locator(".pad.on .pad-title")).toHaveText(["Home and away"]);
    await noWarning(page);
  });

  test("open › takes a groove to the rack and a song to the Song tab", async ({ page }) => {
    await bootApp(page, "/app/");
    await pad(page, "Colours").locator(".pad-open").click();
    await expect(page.locator(".tabbar .tab.on")).toContainText("Editor");
    const colours = demos.find((d) => d.title === "Colours").groove;
    await expect(control(page, "keys")
      .locator("textarea")).toHaveValue(colours.keys);
    await page.locator(".tabbar .tab", { hasText: "Listen" }).click();
    await pad(page, "Home and away").locator(".pad-open").click();
    await expect(page.locator(".tabbar .tab.on")).toContainText("Song");
    await expect(page.locator(".song-editor")).toContainText("Gb::maj/C"); // its far point
  });

  test("a changed demo is saved as your own, and the demo stays as it was", async ({ page }) => {
    await bootApp(page, "/app/");
    await pad(page, "Colours").locator(".pad-open").click();
    await page.locator(".transport-bpm input[type=range]").fill("90"); // tempo is on the top bar
    await page.locator(".song-actions").getByRole("button", { name: "Save" }).click();
    await page.getByPlaceholder("My Cool Groove").fill("My Colours");
    await page.locator(".modal-actions").getByRole("button", { name: "Save" }).click();
    await expect(page.locator(".song-current")).toHaveText("My Colours");

    await bootApp(page, "/app/");
    await page.locator(".tabbar .tab", { hasText: "Library" }).click();
    await expect(page.locator(".lib-row", { hasText: "My Colours" })).toBeVisible();
    await page.locator(".tabbar .tab", { hasText: "Listen" }).click();
    await pad(page, "Colours").locator(".pad-open").click();
    await expect(page.locator(".transport-bpm .slider-val")).toHaveText(String(demos.find((d) => d.title === "Colours").groove.bpm));
  });

  test("a demo doesn't replace unsaved changes without asking", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
    await page.locator(".transport-bpm input[type=range]").fill("90"); // tempo is on the top bar
    await page.locator(".tabbar .tab", { hasText: "Listen" }).click();
    let asked = "";
    page.once("dialog", (d) => { asked = d.message(); d.dismiss(); });
    await pad(page, "Colours").locator(".pad-play").click();
    await expect.poll(() => asked).toContain("aren't saved");
    await expect(page.locator(".song-current")).toHaveText("untitled");
    await expect(page.locator(".pad.loading, .pad.on")).toHaveCount(0);
  });

  test("the shelf folds to one line and stays folded after a reload", async ({ page }) => {
    await bootApp(page, "/app/");
    const fold = page.locator(".shelf-fold");
    await fold.click();
    await expect(fold).toHaveAttribute("aria-expanded", "false");
    await expect(page.locator(".pad")).toHaveCount(0);
    await bootApp(page, "/app/");
    await expect(page.locator(".pad")).toHaveCount(0);
    await fold.focus();
    await page.keyboard.press("Enter");
    await expect(page.locator(".pad")).toHaveCount(demos.length);
    await page.keyboard.press(" ");
    await expect(page.locator(".pad")).toHaveCount(0);
  });

  test("the Library lists the demos first, and a demo song only there", async ({ page }) => {
    await bootApp(page, "/app/");
    await page.locator(".tabbar .tab", { hasText: "Library" }).click();
    const first = page.locator(".lib-folder").first();
    await expect(first.locator(".lib-folder-name")).toHaveText("Demos");
    await expect(first.locator(".lib-row")).toHaveCount(demos.length);
    await expect(page.locator(".lib-row", { hasText: "Leaving Home" })).toHaveCount(1);
    await first.locator(".lib-row", { hasText: "A groove with a feel" }).click();
    await expect(page.locator(".song-current")).toHaveText("A groove with a feel");
  });
});

test.describe("the Editor", () => {
  const drumNotes = (page) => player(page).evaluate((el) => el.notes.filter((n) => n.drum).length);
  const newTake = async (page, change) => {
    const src = () => player(page).evaluate((el) => el.src ?? "");
    await expect.poll(src).toMatch(/^blob:/); // or the first take would count as the new one
    const before = await src();
    await change();
    await expect.poll(src).not.toBe(before);
  };
  const editor = async (page) => {
    await bootApp(page, "/app/");
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
  };

  // 260 presses of Tab never reached one of the Editor's knobs, and crossing the drum grid
  // took one press for each of its 128 cells.
  test("every knob is a slider the keyboard reaches and turns, and its number can be typed", async ({ page }) => {
    await editor(page);
    const knobs = page.locator(".knob");
    expect(await knobs.count()).toBeGreaterThan(30);
    const names = await knobs.getByRole("slider").evaluateAll((all) => all.map((s) => s.getAttribute("aria-label")));
    expect(names).toHaveLength(await knobs.count());
    expect(names.filter((name) => !name)).toEqual([]);
    const unnamed = await page.getByRole("slider").evaluateAll((all) => all.filter((s) => !s.getAttribute("aria-label")).length);
    expect(unnamed).toBe(0); // the sliders for whole numbers too

    let presses = 0; // Tab reaches one, as it does a button
    while (!(await page.evaluate(() => !!document.activeElement.closest(".knob"))) && presses++ < 120) {
      await page.keyboard.press("Tab");
    }
    expect(presses).toBeLessThan(120);

    const length = control(page, "seconds").locator(".knob");
    const shown = async () => Number(await length.locator(".knob-val").innerText());
    await length.getByRole("slider").focus();
    await expect(length.getByRole("slider")).toHaveAttribute("aria-valuetext", "60");
    await page.keyboard.press("ArrowUp");
    expect(await shown()).toBeGreaterThan(60);
    await page.keyboard.press("ArrowDown");
    expect(await shown()).toBe(60);
    await page.keyboard.press("Home");
    const least = await shown();
    await page.keyboard.press("PageUp");
    expect(await shown()).toBeGreaterThan(least);
    await page.keyboard.press("End");
    expect(await shown()).toBe(5400); // an hour and a half
    await page.keyboard.press("Enter"); // the number, to type
    await page.keyboard.press("ControlOrMeta+A");
    await page.keyboard.type("90");
    await page.keyboard.press("Enter");
    expect(await shown()).toBe(90);
    await expect(length.getByRole("slider")).toBeFocused(); // and the knob has the keys again
  });

  // A setting's name was text beside its control: the group it sits in had no name, and
  // its field had none, or its placeholder's ("epiano" for each voice's sound).
  test("every control in the Editor is heard with its setting's name", async ({ page }) => {
    await editor(page);
    await expect(page.locator(".knob").first()).toBeVisible();
    const tree = await page.locator("main").ariaSnapshot();
    const nameless = tree.split("\n").filter((line) =>
      /^\s*- (group|textbox|combobox|spinbutton|switch|slider|checkbox)(\s*\[[^\]]*\])*\s*(:|$)/.test(line));
    expect(nameless).toEqual([]);
    const named = [["group", "Chord length", 1], ["group", "Touch", 2], ["textbox", "Chart", 1],
      ["switch", "Shuffle roots", 1], ["switch", "Play once", 1], ["switch", "Lock to kick", 1],
      ["switch", "Separate tracks", 1], ["combobox", "Style", 1], ["combobox", "Ghost drum", 1],
      ["combobox", "Sound", 2], ["combobox", "soprano", 1], ["combobox", "bass", 1],
      ["textbox", "Pocket", 1], ["textbox", "Motif", 1], ["spinbutton", "Seed", 1]];
    for (const [role, name, count] of named) {
      await expect(page.getByRole(role, { name, exact: true }), `${role} ${name}`).toHaveCount(count);
    }
  });

  // A sound's ▶ in the browser was a span inside the button that picks it: Tab passed it
  // by, and a screen reader heard one button, "▶ Vibraphone", that only picked.
  test("each sound in the browser can be heard from the keyboard before it's picked", async ({ page }) => {
    await editor(page);
    const sound = page.locator(".instrument-picker").first().getByRole("combobox"); // not the SoundFont's
    const before = await sound.inputValue();
    await page.locator(".browse-toggle").first().click();
    await page.getByRole("button", { name: "Music Box", exact: true }).focus();
    await page.keyboard.press("Tab");
    const hear = page.getByRole("button", { name: "Preview Vibraphone", exact: true });
    await expect(hear).toBeFocused();
    await page.keyboard.press("Enter");
    const audition = page.locator("song-player[hidden]");
    await expect.poll(() => audition.evaluate((el) => el.src || "")).not.toBe("");
    expect((await takeSends(page, audition)).programs.map(([, program]) => program)).toContain(11);
    await expect(sound).toHaveValue(before); // heard, not picked
    await page.keyboard.press("Tab");
    await expect(page.getByRole("button", { name: "Vibraphone", exact: true })).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(sound).toHaveValue("Vibraphone");
  });

  test("the drum grid is one stop for Tab, with arrows inside, and says which steps play", async ({ page }) => {
    await editor(page);
    const drums = control(page, "perc_main");
    const cells = drums.locator(".seq-cell");
    await expect(cells.first()).toBeVisible();
    expect(await cells.evaluateAll((all) => all.filter((c) => c.tabIndex === 0).length)).toBe(1);
    const focused = () => page.evaluate(() => document.activeElement.getAttribute("aria-label"));
    await cells.first().focus();
    const [first] = (await focused()).split(" step ");
    await page.keyboard.press("ArrowRight");
    expect(await focused()).toBe(`${first} step 2`);
    await page.keyboard.press("ArrowDown");
    const [second] = (await focused()).split(" step ");
    expect(second).not.toBe(first);
    await page.keyboard.press("End");
    const last = await focused();
    expect(last).toBe(`${second} step ${await drums.locator(".seq-row").nth(1).locator(".seq-cell").count()}`);
    const cell = drums.getByRole("button", { name: last, exact: true });
    const was = await cell.getAttribute("aria-pressed");
    await page.keyboard.press("Space");
    await expect(cell).toHaveAttribute("aria-pressed", was === "true" ? "false" : "true");
    await page.keyboard.press("Tab"); // out of the grid in one press
    expect(await page.evaluate(() => !!document.activeElement.closest(".seq-grid"))).toBe(false);
    await page.keyboard.press("Shift+Tab"); // and back, where it was
    expect(await focused()).toBe(last);
  });

  test("the Length knob turns finely at short lengths and still reaches an hour and a half", async ({ page }) => {
    await editor(page);
    const knob = control(page, "seconds").locator(".knob");
    const shown = async () => Number(await knob.locator(".knob-val").innerText());
    await expect(knob.locator(".knob-val")).toHaveText("60");
    await knob.evaluate((el) => el.scrollIntoView({ block: "center" })); // room to drag both ways
    const box = await knob.locator("svg").boundingBox();
    const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x, y - 1);
    expect(await shown()).toBeGreaterThan(60);
    expect(await shown(), "one pixel up from a minute").toBeLessThanOrEqual(64);
    await page.mouse.move(x, y - 10);
    expect(await shown(), "ten pixels up from a minute").toBeLessThanOrEqual(90);
    await page.mouse.move(x, y - 200);
    expect(await shown()).toBe(5400);
    await page.mouse.move(x, y + 200);
    expect(await shown()).toBe(4);
    await page.mouse.up();
    // One notch up, from the bottom: a ratio of 4 s is less than a step, and it still moves.
    // Sent to the knob itself: Playwright's wheel lands where the page has scrolled to.
    // The knob keeps the wheel, so the page doesn't scroll under it.
    const scrolled = await knob.evaluate((el) =>
      el.dispatchEvent(new WheelEvent("wheel", { deltaY: -100, bubbles: true, cancelable: true })));
    expect(scrolled, "the page scrolls too").toBe(false);
    await expect(knob.locator(".knob-val")).toHaveText("6");
  });

  test("the fill rate ramps: its start and end dials make a path that plays, and × makes it one rate again", async ({ page }) => {
    await editor(page);
    const cell = control(page, "perc_fill_rate");
    const rate = cell.locator(".fill-rate > .knob .knob-val");
    const dial = (end) => cell.locator(`[data-end="${end}"] .knob`);
    const turn = async (knob, value) => {
      await knob.locator(".knob-val").click();
      await knob.locator("input").fill(value);
      await knob.locator("input").press("Enter");
    };
    await expect(cell.locator(".ramp.unset")).toBeVisible();
    const before = await rate.innerText();
    await expect(dial("start").locator(".knob-val")).toHaveText(before); // a ramp starts at the rate

    await newTake(page, () => turn(dial("end"), "0.6"));
    await expect(cell.locator(".ramp.unset")).toHaveCount(0);
    await expect(rate).toHaveCount(0); // the ramp stands for the rate now
    await expect(dial("start").locator(".knob-val")).toHaveText(before);
    await expect(dial("end").locator(".knob-val")).toHaveText("0.60");
    await noWarning(page);

    await newTake(page, () => cell.getByTitle(/no ramp/).click());
    await expect(rate).toHaveText(before);
    await expect(cell.locator(".ramp.unset")).toBeVisible();
  });

  test("every setting has one place: a module, or the top bar", async ({ page }) => {
    await editor(page);
    const names = await page.evaluate(async () => (await (await fetch("/api/schema")).json()).params.map((p) => p.name));
    const placed = await page.locator("[data-param]").evaluateAll((els) => els.map((e) => e.dataset.param));
    expect(new Set(placed).size, "a setting is placed twice").toBe(placed.length);
    // Pattern stands for the library groove and stages too, Fills for fills from a groove;
    // tempo is on the top bar.
    const elsewhere = ["perc_main_key", "perc_stages", "perc_intr_keys", "bpm"];
    expect([...placed, ...elsewhere].filter((n) => n !== "feel").sort()).toEqual([...names].sort());
    await expect(page.locator(".transport-bpm input[type=range]")).toBeVisible();
  });

  test("its controls have musical names, and it fits on about a screen and a half", async ({ page }) => {
    await editor(page);
    await expect(page.locator(".module-name")).toHaveText(["Chords", "Drums", "Voices", "Bass", "Drums", "Feel", "Time", "Lead", "Mix"]);
    for (const [name, label] of [["counterpoint_suspension_prob", "Suspensions"], ["satb_style", "Motion"],
      ["perc_ghost_rate", "Ghosts"], ["chord_interrupters", "Chord rhythms"], ["split_stems", "Separate tracks"]]) {
      await expect(page.locator(`[data-param="${name}"] > .cell-label > span`).first()).toHaveText(label);
    }
    await expect(page.locator(".cell-label")).not.toContainText(["perc", "prob", "satb style"]);
    // Its help gives the names a song file and the command line use.
    await expect(page.locator('[data-param="bass_style"] .info')).toHaveAttribute("data-tip",
      /In a song file: bass\.style · Command line: --bass-style$/);
    // It was four screens; now it's a score and a strip, nothing folded or hidden.
    const height = await page.locator("main.modules").evaluate((el) => el.getBoundingClientRect().height);
    expect(height).toBeLessThan(1350);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(1280);
  });

  test("Pattern plays the lit one of its three, and choosing one turns the stronger ones off", async ({ page }) => {
    await editor(page);
    await page.getByRole("button", { name: "+ New" }).click(); // a groove with a drum pattern
    const pattern = control(page, "perc_main");
    const lit = pattern.locator(".sources .seg.on");
    const source = (name) => pattern.locator(".sources").getByRole("button", { name, exact: true });
    await expect(lit).toHaveText("pattern");
    await expect.poll(() => drumNotes(page)).toBeGreaterThan(0);

    await newTake(page, () => source("library groove").click());
    await expect(lit).toHaveText("library groove");
    await pattern.locator("select").selectOption("funk:4/4:med");
    await newTake(page, () => source("stages").click());
    await expect(lit).toHaveText("stages");
    await expect(pattern.locator(".tag code")).toHaveText(["16:qb, eg, qc, eg"]); // the pattern, as a first stage

    // Back to the pattern: the library groove and the stages are off, so the pattern plays.
    await newTake(page, () => source("pattern").click());
    await expect(lit).toHaveText("pattern");
    await expect.poll(() => drumNotes(page)).toBeGreaterThan(0);
    // ... and choosing the library groove again brings back the one it had.
    await source("library groove").click();
    await expect(pattern.locator("select")).toHaveValue("funk:4/4:med");
    await noWarning(page);
  });

  test("the drums' switch on its module silences them, and the module greys out", async ({ page }) => {
    await editor(page);
    await page.getByRole("button", { name: "+ New" }).click();
    await expect.poll(() => drumNotes(page)).toBeGreaterThan(0);
    const drums = page.locator(".module.in-score", { has: page.locator(".module-name", { hasText: "Drums" }) });
    await newTake(page, () => drums.getByRole("switch", { name: "drums" }).click());
    await expect.poll(() => drumNotes(page)).toBe(0);
    await expect(drums).toHaveClass(/\boff\b/);
    await newTake(page, () => drums.getByRole("switch", { name: "drums" }).click());
    await expect.poll(() => drumNotes(page)).toBeGreaterThan(0);
    await expect(drums).not.toHaveClass(/\boff\b/);
  });

  test("the lead's switch on its module plays a hook on a channel of its own", async ({ page }) => {
    const leadNotes = () => player(page).evaluate((el) => el.notes.filter((n) => n.channel === 4).length);
    await editor(page);
    const lead = page.locator(".module", { has: page.locator(".module-name", { hasText: "Lead" }) });
    const turn = () => lead.getByRole("switch", { name: "lead" }).click();
    // Off at home: the module is grey, its controls say why, and nothing plays on its channel.
    await expect(lead).toHaveClass(/\boff\b/);
    await expect(control(page, "lead_density")).toHaveAttribute("title", "Does nothing while the lead is off.");
    await expect(control(page, "lead_motif").locator("input")).toHaveAttribute("placeholder", "made from the seed");
    await expect.poll(leadNotes).toBe(0);

    await newTake(page, turn);
    await expect(lead).not.toHaveClass(/\boff\b/);
    await expect.poll(leadNotes).toBeGreaterThan(0);
    // A written motif: Busy only shapes a made one, so it says it can't change this take.
    await newTake(page, async () => {
      await control(page, "lead_motif").locator("input").fill("q1 e2 e3 h5");
      await control(page, "lead_motif").locator("input").press("Enter");
    });
    await expect(control(page, "lead_density")).toHaveAttribute("title", "Does nothing while the motif is written out.");

    // Without separate tracks there's no channel for it: the switch says so.
    await newTake(page, () => control(page, "split_stems").getByRole("switch").click());
    await expect.poll(leadNotes).toBe(0);
    await expect(lead.locator(".module-switch")).toHaveClass(/\bidle\b/);
    await expect(lead.locator(".module-switch")).toHaveAttribute("title", "Does nothing while separate tracks is off.");
    await noWarning(page);
  });

  test("with a song open, the S·A·T·B boxes are its voices: one emptied plays the Sound", async ({ page }) => {
    await bootApp(page, "/app/");
    // At home, the empty boxes show the Sound that plays them.
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
    await expect(control(page, "voice_instrument").locator("input").first()).toHaveAttribute("placeholder", "epiano");
    await openFromLibrary(page, "Additive melody"); // a flute over organ, set song-wide
    await expect.poll(() => firstSounds(page)).toEqual([73, 16, 16, 16]);
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
    const soprano = control(page, "voice_instrument").locator("input").first();
    await expect(soprano).toHaveValue("73");
    // Emptied, the box shows in grey the Sound that plays the soprano: the song's organ.
    await newTake(page, () => soprano.fill(""));
    await expect(soprano).toHaveAttribute("placeholder", "organ");
    await expect.poll(() => firstSounds(page)).toEqual([16, 16, 16, 16]);
  });

  test("the mixer: a knob left alone shows where its part starts; turned, the take has it", async ({ page }) => {
    await editor(page);
    const strip = (part) => control(page, "mix").locator(`.mixer-strip[data-part="${part}"]`);
    const knob = (part, send) => strip(part).locator(`.mixer-knob[data-send="${send}"]`);
    await expect(control(page, "mix").locator(".mixer-strip")).toHaveCount(6);
    // Left alone: where each part starts, in grey, and nothing in the take sets it.
    await expect(knob("drums", "vol")).toHaveClass(/\bunset\b/);
    await expect(knob("drums", "vol").locator(".knob-val")).toHaveText("118");
    await expect(knob("soprano", "vol").locator(".knob-val")).toHaveText("96");
    await expect(knob("soprano", "pan").locator(".knob-val")).toHaveText("C");
    await expect(knob("bass", "reverb").locator(".knob-val")).toHaveText("0");
    await expect.poll(() => takeHas(page, [9, 7, 66])).toBe(false);

    // Turned: it's set, its strip can go back, and the take sends it.
    await newTake(page, async () => {
      await knob("drums", "vol").locator(".knob-val").click();
      await knob("drums", "vol").locator(".knob-edit").fill("66");
      await knob("drums", "vol").locator(".knob-edit").press("Enter");
    });
    await expect(knob("drums", "vol")).not.toHaveClass(/\bunset\b/);
    await expect(knob("drums", "vol").locator(".knob-val")).toHaveText("66");
    await expect.poll(() => takeHas(page, [9, 7, 66])).toBe(true);
    // Double-clicked, it's left alone again.
    await newTake(page, () => knob("drums", "vol").locator(".knob-svg").dblclick());
    await expect(knob("drums", "vol")).toHaveClass(/\bunset\b/);
    await expect(strip("drums").getByRole("button", { name: "clear the drums's mix" })).toHaveCount(0);
    await expect.poll(() => takeHas(page, [9, 7, 66])).toBe(false);

    // Width moves the voices' pans, and the grey ones say where the take puts them.
    await newTake(page, async () => {
      await control(page, "pan_spread").locator(".knob-val").click();
      await control(page, "pan_spread").locator(".knob-edit").fill("0.5");
      await control(page, "pan_spread").locator(".knob-edit").press("Enter");
    });
    await expect(knob("soprano", "pan").locator(".knob-val")).toHaveText("96");
    await expect(knob("bass", "pan").locator(".knob-val")).toHaveText("32");
    await expect.poll(() => takeHas(page, [0, 10, 96])).toBe(true); // soprano, channel 1
    await expect.poll(() => takeHas(page, [3, 10, 32])).toBe(true); // bass, channel 4

    // What can't sound says why: the lead while it's off; the voices without their tracks.
    await expect(strip("lead")).toHaveAttribute("title", "Does nothing while the lead is off.");
    await expect(strip("drums")).not.toHaveClass(/\bidle\b/);
    await newTake(page, () => control(page, "split_stems").getByRole("switch").click());
    await expect(strip("soprano")).toHaveAttribute("title", "Does nothing while separate tracks is off.");
    await expect(strip("drums")).not.toHaveClass(/\bidle\b/);
    await noWarning(page);
  });

  test("the sustain pedal: chosen on the rack, the take holds the voices with it", async ({ page }) => {
    await editor(page);
    const pedal = control(page, "pedal");
    const choice = (name) => pedal.getByRole("button", { name, exact: true });
    await expect(choice("off")).toHaveClass(/\bon\b/);
    await expect.poll(() => takeHas(page, [0, 64, 127])).toBe(false);
    await newTake(page, () => choice("held").click());
    await expect(choice("held")).toHaveClass(/\bon\b/);
    const sent = (await takeSends(page)).sent.filter(([, c]) => c === 64);
    // Down and up on each voice's channel, and nowhere else.
    expect(sent.map(([ch, , v]) => [ch, v]).sort()).toEqual(
      [[0, 0], [0, 127], [1, 0], [1, 127], [2, 0], [2, 127], [3, 0], [3, 127]]);
    await noWarning(page);
  });

  test("at home the empty chart says what it plays: home's one chord", async ({ page }) => {
    await editor(page);
    const chart = control(page, "keys");
    await chart.getByRole("button", { name: "code" }).click();
    const box = chart.locator("textarea");
    await expect(box).toHaveValue("");
    // It once showed a four-chord chart while one Cmaj7 played.
    const home = await page.evaluate(async () =>
      (await (await fetch("/api/schema")).json()).params.find((p) => p.name === "keys").empty);
    expect(home).toBe("C::maj7");
    await expect.poll(() => player(page).evaluate((el) =>
      [...new Set(el.notes.map((n) => n.pitch % 12))].sort((a, b) => a - b))).toEqual([0, 4, 7, 11]);
    const placeholder = await box.getAttribute("placeholder");
    expect(placeholder.split("\n")[0]).toBe("C::maj7");
    expect(placeholder).toMatch(/empty, it holds home's chord/i);
    expect(placeholder).not.toMatch(/A::min9|G::13|\[A, G\]/);
  });

  test("fills come from your own motifs and from library grooves, in one list", async ({ page }) => {
    await editor(page);
    await page.getByRole("button", { name: "+ New" }).click();
    const fills = control(page, "perc_interrupters");
    await newTake(page, () => fills.getByLabel("add fills from a groove").selectOption("rock:4/4:med"));
    await expect(fills.locator(".tag.from-groove code")).toHaveText(["fills from rock:4/4:med"]);
    await expect(fills.getByLabel("add fills from a groove").locator("option", { hasText: "rock:4/4:med" })).toHaveCount(0);
    await newTake(page, () => fills.getByRole("button", { name: "remove fills from rock:4/4:med" }).click());
    await expect(fills.locator(".tag.from-groove")).toHaveCount(0);
    await noWarning(page);
  });
});

test.describe("the Song tab", () => {
  const openTab = (page, name) => page.locator(".tabbar .tab", { hasText: name }).click();
  const saves = (page) => page.getByRole("button", { name: /save/i });

  test("has one Save, the song's, and says whether this song is the one playing", async ({ page }) => {
    await bootApp(page, "/app/");
    await openTab(page, "Song");
    const plays = page.locator(".song-plays");
    // Home plays, and the tab opens on a new song: it says this one isn't playing.
    await expect(page.locator(".song-title-input")).toHaveValue("Untitled song");
    await expect(plays).toHaveText("Not playing yet: ▸ Generate & Play puts it in place of what plays now.");
    await expect(saves(page)).toHaveText(["Save song"]); // the bar's Save, a preset's, is for the other tabs

    await page.getByRole("button", { name: /Generate & Play/ }).click();
    await expect(page.locator(".tabbar .tab.on")).toContainText("Listen");
    await openTab(page, "Song");
    await expect(plays).toHaveText("Playing on the Listen tab.");
    await page.locator(".song-tempo input").fill("99");
    await expect(plays).toHaveText("Changed since it last played: ▸ Generate & Play plays the changes.");

    await page.locator(".song-title-input").fill("One Save");
    await page.getByRole("button", { name: "Save song" }).click();
    await expect(page.locator(".song-savemsg")).toHaveText("saved as “One Save”");
    await expect(plays).toHaveText("Playing on the Listen tab."); // saving plays what was saved
    await expect(page.locator(".song-current")).toHaveText("One Save");

    // The other tabs keep the bar's Save, which keeps a preset of what plays.
    for (const tab of ["Listen", "Library", "Editor"]) {
      await openTab(page, tab);
      await expect(page.locator(".song-actions").getByRole("button", { name: "Save" })).toBeVisible();
    }
  });

  test("a section's mix: Leaving Home's drums under the strings, carried on where a section says nothing", async ({ page }) => {
    const play = async () => {
      const before = await player(page).evaluate((el) => el.src);
      await page.getByRole("button", { name: /Generate & Play/ }).click();
      await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(before);
    };
    const mixOf = (name) => page.locator(".song-section", { has: page.locator(`.song-section-name[value="${name}"]`) })
      .locator(".song-mix");
    const box = (fold, part, send) => fold.getByLabel(`${part} ${send}`, { exact: true });
    await bootApp(page, "/app/");
    await openFromLibrary(page, "Leaving Home");
    await expect(page.locator(".stem", { hasText: /^lead/ })).toHaveCount(1);
    await openTab(page, "Song");

    const running = mixOf("running 1");
    await expect(running.locator(".song-fold-state")).toHaveText("1 set");
    await running.locator("summary").click();
    await expect(box(running, "drums", "volume")).toHaveValue("66");
    await expect(box(running, "soprano", "volume")).toHaveAttribute("placeholder", "96");
    // Its Width is 0.5: the voices' pans start where it puts them.
    await expect(box(running, "bass", "pan")).toHaveAttribute("placeholder", "32");
    // The last section sets nothing, so the drums stay where the one before left them.
    const last = mixOf("home, but changed");
    await expect(last.locator(".song-fold-state")).toHaveText("nothing set");
    await last.locator("summary").click();
    await expect(box(last, "drums", "volume")).toHaveValue("");
    await expect(box(last, "drums", "volume")).toHaveAttribute("placeholder", "66");
    await expect(last.locator(".song-mix-part", { hasText: "lead" })).toHaveClass(/\bidle\b/);

    // A section's own: set, it plays; emptied, it's gone from the song.
    await box(last, "soprano", "reverb").fill("70");
    await expect(last.locator(".song-fold-state")).toHaveText("1 set");
    await play();
    await expect.poll(() => takeHas(page, [0, 91, 70])).toBe(true);
    await openTab(page, "Song");
    await mixOf("home, but changed").locator("summary").click();
    await box(mixOf("home, but changed"), "soprano", "reverb").fill("");
    await expect(mixOf("home, but changed").locator(".song-fold-state")).toHaveText("nothing set");
    await play();
    await expect.poll(() => takeHas(page, [0, 91, 70])).toBe(false);
  });

  test("a section's lead: Leaving Home shows its violin, and one turned on plays", async ({ page }) => {
    const leadNotes = () => player(page).evaluate((el) => el.notes.filter((n) => n.channel === 4).length);
    const play = async () => {
      const before = await player(page).evaluate((el) => el.src);
      await page.getByRole("button", { name: /Generate & Play/ }).click();
      await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(before);
    };
    await bootApp(page, "/app/");
    await openFromLibrary(page, "Leaving Home");
    await expect(page.locator(".stem", { hasText: /^lead/ })).toHaveCount(1); // it plays, on the Listen tab
    await openTab(page, "Song");
    const folds = page.locator(".song-lead");
    // Its far points race on a violin (program 40), written out; the rest have no lead.
    await expect(folds.locator(".song-fold-state").filter({ hasText: "40" })).toHaveCount(3);
    const far = page.locator(".song-section", { has: page.locator('.song-section-name[value="far point 1"]') });
    await far.locator(".song-lead summary").click();
    await expect(far.locator(".song-lead").getByRole("switch", { name: "lead" })).toHaveAttribute("aria-checked", "true");
    await expect(far.locator(".song-lead input").nth(1)).toHaveValue(/^s5 s#4 s3/);
    // The Editor's lead is a groove's: a song sets its own.
    await openTab(page, "Editor");
    await expect(page.locator('.module-switch[data-param="lead"]').getByRole("switch")).toBeDisabled();

    // A new song: a section's lead turned on plays on the lead's channel; off, nothing does.
    await page.getByRole("button", { name: "+ New" }).click();
    await openTab(page, "Song");
    await page.locator(".song-section textarea").first().fill("D::min7, G::7");
    const fold = page.locator(".song-lead").first();
    await fold.locator("summary").click();
    await expect(fold.locator("input").first()).toBeDisabled();
    await fold.getByRole("switch", { name: "lead" }).click();
    await fold.locator("input").first().fill("flute");
    await expect(fold.locator(".song-fold-state")).toHaveText("flute");
    await play();
    await expect.poll(leadNotes).toBeGreaterThan(0);
    await openTab(page, "Song");
    await fold.locator("summary").click(); // the tab opens with its folds shut
    await fold.getByRole("switch", { name: "lead" }).click();
    await expect(fold.locator(".song-fold-state")).toHaveText("off");
    await play();
    await expect.poll(leadNotes).toBe(0);
  });
  test("a section's pedal: the song's unless it says otherwise, played, and kept in ⤓ .yml", async ({ page }) => {
    await bootWith(page, { songs: { pedalled: { title: "Pedalled", tempo: 120, defaults: { pedal: "held" },
      sections: [{ name: "A", keys: "C::maj7", beats: 4 }, { name: "B", keys: "F::maj7", beats: 4, chord_length: "w", pedal: "off" }] } } });
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe("");
    const home = await player(page).evaluate((el) => el.src);
    await openFromLibrary(page, "Pedalled");
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(home); // its own take
    await openTab(page, "Song");
    const pedalOf = (name) => page.getByRole("group", { name: `${name}'s sustain pedal` });
    await expect(pedalOf("A").getByRole("button", { name: "held" })).toHaveClass(/\bon\b/); // the song's
    await expect(pedalOf("B").getByRole("button", { name: "off" })).toHaveClass(/\bon\b/);
    await pedalOf("B").getByRole("button", { name: "change" }).click();
    await expect(pedalOf("B").getByRole("button", { name: "change" })).toHaveClass(/\bon\b/);

    const before = await player(page).evaluate((el) => el.src);
    await page.getByRole("button", { name: /Generate & Play/ }).click();
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(before);
    await openTab(page, "Song");
    const soprano = (await takeSends(page)).sent.filter(([ch, c]) => ch === 0 && c === 64).map(([, , v]) => v);
    // A held, then B pressed under its one chord: lifted at the join and pressed again.
    expect(soprano).toEqual([127, 0, 127, 0]);

    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "⤓ .yml" }).click();
    const text = await readFile(await (await downloading).path(), "utf8");
    expect(text).toMatch(/defaults:\n(  .*\n)*  pedal: held\n/);
    expect(text).toMatch(/- name: B\n(  .*\n)*  pedal: change\n/);
  });

  test("a song in tuplets and thirds of a beat opens, plays, and keeps them in ⤓ .yml", async ({ page }) => {
    const melody = "[e1 e2 e3]=q [e5 e4 e3 e2 e1]=h";
    await bootWith(page, { songs: { thirds: { title: "Thirds", tempo: 60, sections: [
      { name: "A", keys: "C::maj7, F::maj7", beats: 6, chord_length: "2/3", melody }] } } });
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe("");
    const home = await player(page).evaluate((el) => el.src);
    await openFromLibrary(page, "Thirds");
    await expect.poll(() => player(page).evaluate((el) => el.src)).not.toBe(home);
    const tune = () => player(page).evaluate((el) => el.notes.filter((n) => n.channel === 0)
      .map((n) => n.start * el.bpm / 60).sort((a, b) => a - b).slice(0, 5));
    const starts = await tune();
    [0, 1 / 3, 2 / 3, 1, 1.4].forEach((at, i) => expect(starts[i]).toBeCloseTo(at, 2));
    const chords = await player(page).evaluate((el) => [...new Set(el.notes.filter((n) => n.channel === 1)
      .map((n) => Math.round(n.start * el.bpm / 60 * 3)))].slice(0, 4));
    expect(chords).toEqual([0, 2, 4, 6]); // a chord every 2/3 of a beat, in thirds

    await openTab(page, "Song");
    const pedal = page.getByRole("group", { name: "A's sustain pedal" });
    await pedal.getByRole("button", { name: "held" }).click(); // an edit
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "⤓ .yml" }).click();
    const text = await readFile(await (await downloading).path(), "utf8");
    expect(text).toMatch(new RegExp(`melody: (['"])${melody.replace(/[[\]]/g, "\\$&")}\\1\n`)); // quoted: YAML reads [ as a list
    expect(text).toMatch(/chord_length: ['"]?2\/3['"]?\n/);
    await noWarning(page);
  });
});

test.describe("the Docs tab", () => {
  const openDocs = async (page) => {
    await bootApp(page, "/app/");
    await page.locator(".tabbar .tab", { hasText: "Docs" }).click();
  };
  const nav = (page) => page.locator(".docs-nav");

  test("opens on Leave home, with the instrument's pages and nothing for developers", async ({ page }) => {
    await openDocs(page);
    await expect(page.locator(".docs-body h1").first()).toContainText("Leave home");
    await expect(nav(page).locator(".docs-navsection-label")).toHaveText(["Start", "How to", "Look it up", "Why"]);
    await expect(nav(page).locator(".docs-navitem.on")).toHaveText("Leave home");
    const items = await nav(page).locator(".docs-navitem").allTextContents();
    expect(items.length).toBeLessThanOrEqual(16); // it was 41
    expect(items.filter((t) => /ADR|Architecture|Data flow|Set up for development|command line|CLI|Error codes|index/i.test(t)))
      .toEqual([]);
    // The rest is a step away, on the docs site.
    await expect(nav(page).getByRole("link", { name: /All the docs/ })).toHaveAttribute("href", "../docs/");
    // Its pictures fit the column: the tutorial's first was wider than the screen.
    await expect.poll(() => page.locator(".doc-md img").first().evaluate((img) => img.complete && img.naturalWidth)).toBeGreaterThan(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(1280);
  });

  test("the chord recipes are one of its pages, and a link to a page it doesn't list still opens here", async ({ page }) => {
    await openDocs(page);
    await nav(page).getByRole("button", { name: "Chord recipes", exact: true }).click();
    await expect(page.getByPlaceholder("search recipes…")).toBeVisible();
    await nav(page).getByRole("button", { name: "Everything it does", exact: true }).click();
    await page.locator(".doc-md").getByRole("link", { name: "Your first groove, on the command line" }).click();
    await expect(page.locator(".docs-body h1").first()).toContainText("Your first groove");
    await expect(page).toHaveURL(/\/app\/$/);
    await expect(nav(page).locator(".docs-navitem.on")).toHaveCount(0);
  });
});

// Space just after a take was made, before the synth had made any of its sound, did nothing.
test("Space pressed before any of the take's sound is made plays it once some is, and again calls it off", async ({ page }) => {
  await bootApp(page, "/app/");
  await expect(status(page)).toHaveText("ready");
  const pressedWhileMaking = (presses) => player(page).evaluate(async (el, presses) => {
    window.take ||= await (await fetch(el.src)).arrayBuffer();
    const midi = window.take.slice(0);
    document.activeElement?.blur();
    el.load(midi); // the take, again: none of its sound is made yet
    const made = el.canPlay;
    for (let i = 0; i < presses; i += 1) {
      document.body.dispatchEvent(new KeyboardEvent("keydown", { key: " ", bubbles: true }));
    }
    return made;
  }, presses);
  expect(await pressedWhileMaking(1)).toBe(false);
  await expect.poll(() => player(page).evaluate((el) => el.playing)).toBe(true);
  await page.keyboard.press("Space");
  await expect.poll(() => player(page).evaluate((el) => el.playing)).toBe(false);

  expect(await pressedWhileMaking(2)).toBe(false); // pressed twice: started, then called off
  await expect.poll(() => player(page).evaluate((el) => el.canPlay)).toBe(true);
  await page.waitForTimeout(500);
  expect(await player(page).evaluate((el) => el.playing)).toBe(false);
});

// Space scrolled the page; play and stop were ⌘/Ctrl+Enter alone, which nobody guesses.
test("Space plays and stops, unless it's typing, pressing a button or reading the docs", { tag: "@webkit" }, async ({ page }) => {
  const playing = () => player(page).evaluate((el) => el.playing);
  const scrolled = () => page.evaluate(() => scrollY);
  const nothingFocused = () => page.evaluate(() => document.activeElement?.blur());
  await bootApp(page, "/app/");
  await expect(status(page)).toHaveText("ready");
  await nothingFocused();
  await page.keyboard.press("Space");
  await expect.poll(playing).toBe(true);
  expect(await scrolled()).toBe(0);
  await page.keyboard.press("Space");
  await expect.poll(playing).toBe(false);

  // A space in a field is a space.
  await page.locator(".tabbar .tab", { hasText: "Song" }).click();
  await page.locator(".song-title-input").fill("Two");
  await page.locator(".song-title-input").press("Space");
  await expect(page.locator(".song-title-input")).toHaveValue("Two ");
  expect(await playing()).toBe(false);

  // On a button, Space presses it.
  await page.getByRole("button", { name: "keyboard shortcuts" }).focus();
  await page.keyboard.press("Space");
  const help = page.locator(".modal.shortcuts");
  await expect(help).toBeVisible();
  await expect(help.locator("li", { hasText: "Space" }).first()).toContainText("Play / stop");
  expect(await playing()).toBe(false);
  await page.keyboard.press("Escape");

  // A tab clicked with the mouse keeps the focus, but Space doesn't press it again: it plays.
  await page.locator(".tabbar .tab", { hasText: "Listen" }).click();
  await page.keyboard.press("Space");
  await expect.poll(playing).toBe(true);
  await page.keyboard.press("Space");
  await expect.poll(playing).toBe(false);

  // Reading the docs, Space turns the page.
  await page.locator(".tabbar .tab", { hasText: "Docs" }).click();
  await page.getByRole("button", { name: "Everything it does", exact: true }).click(); // a long page
  await expect(page.locator(".docs-body h1").first()).toContainText("Everything");
  await page.locator(".docs-body h1").first().click(); // reading: the text pressed, not a button
  await page.keyboard.press("Space");
  await expect.poll(scrolled).toBeGreaterThan(0);
  expect(await playing()).toBe(false);
});

// A screen reader heard the Song tab's ↑, ↓, ⧉ and ✕ by their symbols, once for each
// section, and the Editor's ▶ beside each sound as "▶": nothing said what they did, or to what.
test("a phone's keyboard leaves token fields as typed", { tag: "@webkit" }, async ({ page }) => {
  await bootWith(page);
  const untouched = () => page.evaluate(() => [...document.querySelectorAll("input, textarea")]
    .filter((el) => el.matches(".mono, .harm-text, .perc-text"))
    .map((el) => ["autocapitalize", "autocorrect"].every((a) => el.getAttribute(a) === "off")));
  for (const tab of ["Editor", "Song"]) {
    await page.locator(".tabbar .tab", { hasText: tab }).click();
    await expect.poll(async () => (await untouched()).length).toBeGreaterThan(0);
    expect(await untouched(), tab).not.toContain(false);
  }
});

test("sound says it's music, so an iPhone's silent switch leaves it on", { tag: "@webkit" }, async ({ page }) => {
  await bootApp(page, "/app/");
  await page.locator("song-player .play").first().click();
  // Only Safari has the setting; elsewhere there's nothing to set.
  expect(await page.evaluate(() => navigator.audioSession?.type ?? "playback")).toBe("playback");
});

test("a press held on ▶ or ■ still counts, while the player redraws", { tag: "@webkit" }, async ({ page }) => {
  await bootApp(page, "/app/");
  const play = player(page).locator("button.play");
  await expect(play).toBeEnabled({ timeout: 90_000 });
  // Held as long as a finger holds it: the player redraws many times in between.
  const press = async () => {
    await play.hover();
    await page.mouse.down();
    await page.waitForTimeout(300);
    await page.mouse.up();
  };
  const playing = () => player(page).evaluate((el) => el.playing);
  await press();
  await expect.poll(playing).toBe(true);
  await press();
  await expect.poll(playing).toBe(false);
});

test("every button says in words what it does, on every tab", async ({ page }) => {
  await bootApp(page, "/app/");
  await openFromLibrary(page, "Leaving Home");
  const wordless = {};
  for (const tab of ["Listen", "Library", "Song", "Editor"]) {
    await page.locator(".tabbar .tab", { hasText: tab }).click();
    if (tab === "Editor") {
      await page.locator(".browse-toggle").first().click(); // the sounds, each with its ▶
      for (const voice of ["soprano", "bass"]) await page.getByRole("combobox", { name: voice, exact: true }).fill("strings");
    }
    await page.waitForTimeout(300);
    const tree = await page.locator("body").ariaSnapshot();
    const found = tree.split("\n").map((line) => line.match(/^\s*- button "?([^"\[:]*)"?/)?.[1])
      .filter((name) => name !== undefined && !/\p{L}/u.test(name));
    if (found.length) wordless[tab] = found;
  }
  expect(wordless).toEqual({});
  // Each section's names its section.
  await page.locator(".tabbar .tab", { hasText: "Song" }).click();
  const first = await page.locator(".song-section-name").first().inputValue();
  await expect(page.getByRole("button", { name: `Take out ${first}`, exact: true })).toHaveCount(1);
  await expect(page.getByRole("button", { name: `Duplicate ${first}`, exact: true })).toHaveCount(1);
  await expect(page.getByRole("button", { name: `Move ${first} down`, exact: true })).toHaveCount(1);
});

test.describe("the header", () => {
  test("is the name, who made it and the transport; the site's links are in the footer, once", async ({ page }) => {
    await bootApp(page, "/app/");
    const header = page.locator(".topbar");
    await expect(header.locator("h1")).toHaveText("CAPRICORN");
    await expect(header.locator(".byline")).toHaveText("by Galen Spikes");
    await expect(header).not.toContainText("every knob");
    await expect(header.locator("a")).toHaveCount(1); // the byline's
    for (const href of ["../", "../chords.html", "../docs/", "https://github.com/galenspikes/music-generator"]) {
      await expect(page.locator(`a[href="${href}"]`), href).toHaveCount(1);
      await expect(page.locator(`.footer a[href="${href}"]`), href).toHaveCount(1);
    }
    // The tabs come up the page (they were 157 px down at 1280x900).
    expect(await page.locator(".tabbar").evaluate((el) => el.getBoundingClientRect().top)).toBeLessThan(130);
  });

  test("the tempo says its number where it can be read, and its name to a screen reader", async ({ page }) => {
    // A range input won't shrink below its own width, so the number ran out of the
    // tempo's box and lay under the SoundFont menu: it could be dragged but not read.
    await bootApp(page, "/app/");
    await page.locator(".transport-bpm input").fill("96");
    const number = page.locator(".transport-bpm .slider-val");
    await expect(number).toHaveText("96");
    const box = (at) => page.locator(at).evaluate((el) => el.getBoundingClientRect().toJSON());
    const [said, bpm, fonts] = [await box(".transport-bpm .slider-val"), await box(".transport-bpm"), await box(".soundfont")];
    expect(said.right).toBeLessThanOrEqual(bpm.right);
    expect(said.right).toBeLessThanOrEqual(fonts.left);
    expect(await number.evaluate((el, { x, y }) => el.contains(document.elementFromPoint(x, y)),
      { x: said.left + said.width / 2, y: said.top + said.height / 2 })).toBe(true);
    await expect(page.getByRole("slider", { name: "Tempo" })).toHaveValue("96");
  });

  test("each of its fonts is as tall as the font says, on any system", async ({ page }) => {
    // Plex Mono at 600, the weight of every button, carries an old table of heights that
    // Chrome on Linux read in place of the font's own: its buttons stood a third taller
    // there than on a Mac, and the tabs came down past 130.
    await bootApp(page, "/app/");
    const heights = await page.evaluate(async () => {
      const out = {};
      for (const face of document.fonts) {
        await document.fonts.load(`${face.weight} 100px "${face.family}"`);
        const line = document.createElement("div");
        line.style.cssText = `font: ${face.weight} 100px "${face.family}"; line-height: normal`;
        line.textContent = "Save 01";
        document.body.append(line);
        out[`${face.family} ${face.weight}`] = line.getBoundingClientRect().height;
        line.remove();
      }
      return out;
    });
    expect(Object.keys(heights)).toContain("IBM Plex Mono 600");
    // Ascent 1025 and descent 275 to the 1000 of its size: 130 px, give or take rounding.
    for (const [face, height] of Object.entries(heights)) expect(height, face).toBeLessThan(134);
  });

  // Plex has none of ▸ ♫ ⚙ ⤓ and the like: left to a system's fonts, they look different
  // on a Mac and on Linux, and their buttons differ in height (tools/symbol_font.py).
  test("every symbol on every tab is drawn in a font it comes with", async ({ page }) => {
    await bootApp(page, "/app/");
    const found = {};
    let checked = 0;
    const look = async (where) => {
      const result = await systemFonts(page);
      checked += result.checked;
      if (result.found.length) found[where] = result.found;
    };
    await page.locator(".tabbar .tab", { hasText: "Editor" }).click();
    await page.locator("button.hm", { hasText: "build" }).click();
    await look("Editor, build");
    await page.locator(".help-btn").click();
    await look("shortcuts");
    await page.keyboard.press("Escape");
    await openFromLibrary(page, "Leaving Home"); // so the Song tab has all of its parts
    await expect(page.locator("song-player").first()).toContainText("4:44", { timeout: 60_000 });
    for (const tab of ["Listen", "Library", "Song", "Editor", "Docs"]) {
      await page.locator(".tabbar .tab", { hasText: tab }).click();
      if (tab === "Song") await expect(page.locator(".song-section").first()).toBeVisible();
      if (tab === "Docs") await expect(page.locator(".docs-body h1").first()).toBeVisible();
      await look(tab);
    }
    expect(found).toEqual({});
    expect(checked).toBeGreaterThan(30);
  });

  test("the bar of New, Save, Home, Export and Import isn't on the Docs tab", async ({ page }) => {
    await bootApp(page, "/app/");
    for (const [tab, shown] of [["Listen", true], ["Library", true], ["Song", true], ["Editor", true], ["Docs", false]]) {
      await page.locator(".tabbar .tab", { hasText: tab }).click();
      await expect(page.locator(".songbar"), tab).toHaveCount(shown ? 1 : 0);
    }
  });
});

test.describe("on a phone", () => {
  test("the player never covers the footer: scrolled to the end, every tab's footer is above it", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await bootApp(page, "/app/");
    const clear = async (where) => {
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      const { footer, player, covers } = await page.evaluate(() => {
        const f = document.querySelector(".footer").getBoundingClientRect();
        // The player floats at the bottom on the Listen tab; the Editor's module picker on its own.
        const floating = [...document.querySelectorAll(".player-wrap song-player, .module-picker")]
          .map((el) => el.getBoundingClientRect()).filter((r) => r.height > 0);
        const top = Math.min(...floating.map((r) => r.top));
        return { footer: f.bottom, player: top, covers: floating.length > 0 && f.bottom > top };
      });
      expect(covers, `${where}: the footer ends at ${footer}, under something from ${player}`).toBe(false);
    };
    for (const tab of ["Listen", "Library", "Song", "Editor", "Docs"]) {
      await page.locator(".tabbar .tab", { hasText: tab }).click();
      await page.waitForTimeout(300);
      await clear(tab);
    }
    // The shortest page: the demos folded away.
    await page.locator(".tabbar .tab", { hasText: "Listen" }).click();
    await page.locator(".shelf-fold").click();
    await clear("Listen, demos folded");
  });
});
