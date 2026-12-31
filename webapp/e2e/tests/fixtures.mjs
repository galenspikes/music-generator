// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Shared setup: every test fails on an uncaught page error or a console
// error, and `bootApp` waits for the in-browser engine to come up.
import { test as base, expect } from "@playwright/test";

export const test = base.extend({
  page: async ({ page }, use) => {
    const problems = [];
    page.on("pageerror", (err) => problems.push(`page error: ${err.message}`));
    page.on("console", (msg) => {
      if (msg.type() === "error") problems.push(`console error: ${msg.text()}`);
    });
    await use(page);
    expect(problems, "the page logged errors").toEqual([]);
  },
});

export { expect };

/** The request for the default SoundFont, to hold back or answer with something else. */
export const FONT = "**/app/sound/MuseScore_General.sf3";

/** Open an app and wait for the engine splash to appear and go away. */
export async function bootApp(page, path) {
  await page.goto(path);
  const splash = page.locator("#mg-engine-splash");
  await splash.waitFor({ state: "attached", timeout: 30_000 }).catch(() => {});
  await splash.waitFor({ state: "detached", timeout: 150_000 });
}

/** Two songs for the tests, by the name each is saved under. */
export const SONGS = {
  "first-tune": { title: "First Tune", tempo: 148,
    defaults: { chord_length: "h", satb: "arpeggio", bass: { style: "octaves", step: 0.5 },
                perc: { main: "ebg,eg,ecg,eg", interrupters: ["sb,sc,sb,sc,sg,sg,sj"], fill_rate: 0.2 } },
    sections: [{ name: "A", keys: "C::maj7, A::min7, D::min7, G::13", repeat: 4 },
               { name: "B", keys: "F::maj7, G::7", repeat: 2 }] },
  "second-tune": { title: "Second Tune", tempo: 90, sections: [{ name: "A", keys: "D::min7, G::7", repeat: 4 }] },
};

/** Open the instrument with things already saved: songs and presets by name. */
export async function bootWith(page, { songs = SONGS, presets = {} } = {}) {
  await bootApp(page, "/app/");
  const requests = [
    ...Object.entries(songs).map(([name, song]) => [`/api/songs/${name}`, { song }]),
    ...Object.entries(presets).map(([name, preset]) => [`/api/presets/${name}`, preset]),
  ];
  await page.evaluate(async (all) => {
    for (const [url, body] of all) {
      const res = await fetch(url, { method: "POST", body: JSON.stringify(body),
                                     headers: { "content-type": "application/json" } });
      if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
    }
  }, requests);
  await bootApp(page, "/app/"); // so the library lists them
}

/** Open a song or a preset from the Library tab. */
export async function openFromLibrary(page, title) {
  await page.locator(".tabbar .tab", { hasText: "Library" }).click();
  // By its title: a description may have the same words.
  await page.locator(".lib-row", { has: page.locator(".lib-row-title").getByText(title, { exact: true }) }).click();
}

/** A control in the Editor, by the setting it sets (its name in the engine, as
 *  `bass_step`): its label can change, this can't. */
export const control = (page, name) => page.locator(`[data-param="${name}"]`);

/** Text drawn in a font that didn't come with the page (a system's own), as
 *  [the text, the font]: every element whose own text has a character past ASCII.
 *  Chromium says which fonts drew a node. */
export async function systemFonts(page) {
  await page.evaluate(() => document.fonts.ready);
  const marked = await page.evaluate(() => {
    let n = 0;
    for (const el of document.querySelectorAll("body *")) {
      const own = [...el.childNodes].filter((c) => c.nodeType === 3).map((c) => c.data).join("");
      if (/[^\x00-\x7f]/.test(own) && el.getClientRects().length) { el.dataset.symbolCheck = ""; n++; }
    }
    return n;
  });
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("DOM.enable");
  await cdp.send("CSS.enable");
  const { root } = await cdp.send("DOM.getDocument", { depth: -1 });
  const { nodeIds } = await cdp.send("DOM.querySelectorAll", { nodeId: root.nodeId, selector: "[data-symbol-check]" });
  const found = [];
  for (const nodeId of nodeIds) {
    const { fonts } = await cdp.send("CSS.getPlatformFontsForNode", { nodeId });
    const system = fonts.filter((f) => !f.isCustomFont).map((f) => f.familyName);
    if (system.length) {
      const { outerHTML } = await cdp.send("DOM.getOuterHTML", { nodeId });
      found.push([outerHTML.replace(/<[^>]+>/g, "").trim().slice(0, 40), system.join(", ")]);
    }
  }
  await page.evaluate(() => document.querySelectorAll("[data-symbol-check]").forEach((el) => delete el.dataset.symbolCheck));
  await cdp.detach();
  return { checked: marked, found };
}
