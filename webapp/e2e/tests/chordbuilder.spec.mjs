// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// ChordBuilder (/chordbuilder/), running its engine in the browser.
import { bootApp, expect, test } from "./fixtures.mjs";

const statusLine = (page) => page.getByText(/\d+ chords? · /).first();
const button = (within, name) => within.getByRole("button", { name, exact: true });
const card = (page, n) => page.locator(".chord-card:not(.group-card)").nth(n);

/** Count the notes that start, and answer requests for sounds with `sounds.serve`:
 *  wait for the promise it returns, then load them, or fail if it's false. */
async function watchSounds(page) {
  const sounds = { serve: async () => true, started: () => page.evaluate(() => window.notes) };
  await page.addInitScript(() => {
    window.notes = 0;
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      window.notes += 1;
      return start.apply(this, args);
    };
  });
  // The context's route, not the page's: ChordBuilder's service worker asks for them.
  // (A failure is a 203: not cached, like a real one, and no error in the console.)
  await page.context().route(/midi-js-soundfonts.*-(ogg|mp3)\.js/, async (route) =>
    (await sounds.serve()) ? route.continue() : route.fulfill({ status: 203, body: "not a sound" }));
  return sounds;
}

/** Hold sounds back until the function this returns is called. */
function hold(sounds) {
  let release;
  const held = new Promise((resolve) => { release = () => resolve(true); });
  sounds.serve = () => held;
  return release;
}

/** Nothing sounds any more, however long you wait. */
async function expectSilence(page, sounds) {
  await page.waitForTimeout(300); // what had already been set going
  const before = await sounds.started();
  await page.waitForTimeout(1200);
  expect(await sounds.started()).toBe(before);
}

test.describe("ChordBuilder", () => {
  test("builds a progression, plays it, and keeps it in the library", async ({ page }) => {
    await bootApp(page, "/chordbuilder/");
    const addChord = page.getByRole("button", { name: "+ Chord" });
    await addChord.click();
    await addChord.click();
    await expect(statusLine(page)).toContainText("2 chords");

    await page.getByRole("button", { name: /Play/ }).first().click();
    await page.waitForTimeout(1000);
    await page.getByRole("button", { name: /Stop/ }).first().click();

    await page.getByRole("button", { name: /Save/ }).first().click();
    await page.getByRole("textbox").first().fill("E2E progression");
    await page.getByRole("button", { name: /^save$/i }).last().click();

    await page.getByRole("button", { name: "Library" }).click();
    await expect(page.getByText("E2E progression")).toBeVisible();

    await bootApp(page, "/chordbuilder/");
    await page.getByRole("button", { name: "Library" }).click();
    await expect(page.getByText("E2E progression")).toBeVisible();
  });

  test("the save form opens with its name filled in", async ({ page }) => {
    await bootApp(page, "/chordbuilder/");
    // The name in the field the moment it appears: one that changes after
    // that gets mixed into what you type.
    await page.evaluate(() => {
      new MutationObserver((_, observer) => {
        const field = document.querySelector(".save-title-input");
        if (!field) return;
        window.nameAtOpen = field.value;
        observer.disconnect();
      }).observe(document.body, { childList: true, subtree: true });
    });
    await page.getByRole("button", { name: "+ Chord", exact: true }).click();
    await page.locator(".save-btn-top").click();
    await expect(page.locator(".save-title-input")).toHaveValue(/ new #1$/);
    expect(await page.evaluate(() => window.nameAtOpen)).toMatch(/ new #1$/);
  });

  test("keeps every progression you save, and asks before dropping one you haven't", async ({ page }) => {
    await bootApp(page, "/chordbuilder/");
    const button = (name) => page.getByRole("button", { name, exact: true });
    const name = page.locator(".build-status-name");
    const error = page.locator(".save-error");
    const card = (title) => page.locator(".library-card", // the open one is marked "editing"
      { has: page.locator(".library-card-title", { hasText: new RegExp(`^${title}(editing)?$`) }) });
    const fillTitle = async (title) => {
      await page.locator(".save-btn-top").click();
      await page.locator(".save-title-input").fill(title);
    };
    const confirmSave = page.locator(".save-confirm-btn");

    // Titles that look alike once they're ids.
    const titles = ["Vamp #1", "Vamp 1", "夜", "朝"];
    for (const title of titles) {
      await button("+ Chord").click();
      await expect(name).toHaveText(/new progression/);
      await fillTitle(title);
      await confirmSave.click();
      await expect(name).toHaveText(title);
      await button("+ new").click(); // saved: no question
      await expect(name).toHaveText("new progression");
    }
    await button("Library").click();
    for (const title of titles) await expect(card(title)).toHaveCount(1);

    // A title that's taken: asks, and replaces only that one.
    await button("Build").click();
    await button("+ Chord").click();
    await button("+ Chord").click();
    await fillTitle("Vamp 1");
    await confirmSave.click();
    await expect(error).toContainText("You already have “Vamp 1”");
    await expect(confirmSave).toHaveText("Replace");
    await page.locator(".save-title-input").fill("Vamp 2"); // another title instead
    await expect(confirmSave).toHaveText("Save");
    await page.locator(".save-title-input").fill("Vamp 1");
    await confirmSave.click();
    await confirmSave.click();
    await expect(name).toHaveText("Vamp 1");
    await button("Library").click();
    await expect(page.locator(".library-card")).toHaveCount(4);
    await expect(card("Vamp 1").locator(".mini-chip")).toHaveCount(2); // the new chords

    // Unsaved chords: + new and Load both ask.
    await button("Build").click();
    await button("+ new").click();
    await button("+ Chord").click();
    await button("+ new").click();
    await expect(page.getByText("discard unsaved changes?")).toBeVisible();
    await button("cancel").click();
    await button("Library").click();
    await card("夜").getByRole("button", { name: "Load" }).click();
    await card("夜").getByRole("button", { name: "Cancel" }).click();
    await button("Build").click();
    await expect(name).toContainText("new progression");
    await button("Library").click();
    await card("夜").getByRole("button", { name: "Load" }).click();
    await card("夜").getByRole("button", { name: "Discard unsaved chords" }).click();
    await expect(name).toHaveText("夜"); // loaded, with nothing unsaved

    // Deleting the open one: its chords stay, as something that isn't saved.
    await button("Library").click();
    await card("夜").getByRole("button", { name: "Delete" }).click();
    await card("夜").getByRole("button", { name: "Confirm delete" }).click();
    await button("Build").click();
    await expect(name).toHaveText(/new progression\s*•/);

    // Storage is full: it says so, and the dialog stays.
    await page.evaluate(() => {
      Storage.prototype.setItem = () => { throw new DOMException("full", "QuotaExceededError"); };
    });
    await fillTitle("Too Much");
    await confirmSave.click();
    await expect(error).toContainText("Not saved");
    await page.locator(".sheet-close").click();
    await expect(name).toContainText("new progression");
  });

  test("a group plays at ×1, and an emptied one is skipped", async ({ page }) => {
    const sounds = await watchSounds(page);
    await bootApp(page, "/chordbuilder/");
    const group = page.locator(".group-card");
    await button(page, "+ Group").click();
    await button(group, "Decrease ×").first().click();
    await expect(statusLine(page)).toContainText("2 chords");
    await button(page, "▸ Play").click();
    await expect.poll(sounds.started).toBeGreaterThan(0);
    await button(page, "■ Stop").click();

    await button(page, "+ Chord").click();
    await expect(statusLine(page)).toContainText("3 chords");
    const label = await card(page, 2).locator(".card-chord-label").textContent();
    await button(group, "Remove chord").first().click();
    await button(group, "Remove chord").first().click();
    await expect(statusLine(page)).toContainText("1 chord ");
    await expect(page.locator(".builder-err")).toHaveCount(0);
    await expect(card(page, 0).locator(".card-chord-label")).toHaveText(label); // its own notes
    await button(page, "▸ Play").click();
    await expect(page.locator(".monitor-chord")).toHaveText(label);
  });

  test("Stop stops everything, also while the sounds load", async ({ page }) => {
    const sounds = await watchSounds(page);
    await bootApp(page, "/chordbuilder/");
    await button(page, "+ Chord").click();
    await button(card(page, 0), "Arp").click();
    const play = button(card(page, 0), "Play chord");
    const stop = button(page, "■ Stop");

    let release = hold(sounds);
    await play.click();
    await stop.click();
    release();
    await page.waitForTimeout(2000); // the sounds load, and stay quiet
    expect(await sounds.started()).toBe(0);

    release = hold(sounds); // another instrument's sounds
    await page.locator(".instrument-select").selectOption("electric_piano_1");
    await play.click();
    await play.click();
    release();
    await expect.poll(sounds.started).toBeGreaterThan(0);
    await stop.click();
    await expectSilence(page, sounds);

    const live = button(page, "● Live"); // loops until there's nothing left to play
    await live.click();
    const before = await sounds.started();
    await expect.poll(sounds.started).toBeGreaterThan(before);
    await button(card(page, 0), "Remove chord").click();
    await expect(page.locator(".monitor-idle")).toContainText("empty");
    await expectSilence(page, sounds);
    await button(page, "+ Chord").click(); // and picks up again
    await expect(page.locator(".monitor-chord")).toBeVisible();

    await button(page, "+ new").click(); // another progression: the old one stops
    await button(page, "yes").click();
    await expectSilence(page, sounds);
  });

  test("sounds that don't load say so, and the next try works", async ({ page }) => {
    const sounds = await watchSounds(page);
    sounds.serve = async () => false;
    await bootApp(page, "/chordbuilder/");
    await button(page, "+ Chord").click();
    await expect(statusLine(page)).toContainText("1 chord");
    await button(page, "▸ Play").click();
    await expect(page.locator(".builder-err")).toContainText("Couldn't load the Grand Piano sounds");
    await expect(page.locator(".monitor-idle")).toBeVisible(); // not shown as playing

    sounds.serve = async () => true;
    await button(page, "▸ Play").click();
    await expect.poll(sounds.started).toBeGreaterThan(0);
    await expect(page.locator(".builder-err")).toHaveCount(0);
  });

  test("a chord without a quality is a plain triad", async ({ page }) => {
    const sounds = await watchSounds(page);
    await page.addInitScript(() =>
      localStorage.setItem("chords_draft_v1", JSON.stringify({ keys: "C, Am/G, [F]*2" })));
    await bootApp(page, "/chordbuilder/");
    await expect(statusLine(page)).toContainText("4 chords");
    for (const [i, label] of ["Cmaj", "Amin/G", "Fmaj"].entries())
      await expect(card(page, i).locator(".card-chord-label")).toHaveText(label);
    await button(card(page, 0), "Play chord").click();
    await expect.poll(sounds.started).toBe(3);

    await card(page, 0).locator(".chip-recipe").click(); // and there's no choosing "none"
    await expect(page.locator(".recipe-card-btn").first()).toBeVisible();
    await expect(page.getByText("bare")).toHaveCount(0);
  });

  test("a progression keeps how each chord plays", async ({ page }) => {
    await bootApp(page, "/chordbuilder/");
    const name = page.locator(".build-status-name");
    await button(page, "+ Group").click();
    await button(page, "+ Chord").click();
    const set = async (...modes) => {
      for (const [i, mode] of modes.entries()) await button(card(page, i), mode).click();
    };
    const expectModes = async (...modes) => {
      for (const [i, mode] of modes.entries())
        await expect(card(page, i).locator(".mode-pill.on")).toHaveText(mode);
    };
    await set("Arp", "Strike", "Sustain");
    await page.locator(".save-btn-top").click();
    await page.locator(".save-title-input").fill("Modes");
    await page.locator(".save-confirm-btn").click();
    await expect(name).toHaveText("Modes");

    await set("Sustain"); // a change like any other
    await expect(name).toHaveText(/Modes\s*•/);
    await page.waitForTimeout(800); // the draft is kept
    await bootApp(page, "/chordbuilder/");
    await expectModes("Sustain", "Strike", "Sustain");
    await expect(name).toHaveText(/Modes\s*•/);

    await button(page, "Library").click();
    await button(page, "Load").click();
    await button(page, "Discard unsaved chords").click();
    await expectModes("Arp", "Strike", "Sustain");
    await expect(name).toHaveText("Modes");
  });
});
