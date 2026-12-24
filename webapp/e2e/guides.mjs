// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The recipes in the how-to guides, done in the instrument as a reader does them. Each
// makes the text its guide shows: tests/guides.spec.mjs checks that, and pictures.mjs
// takes the guides' pictures from them.
import { param } from "./tutorial-1.mjs";

const tab = (page, name) => page.locator(".tabbar .tab", { hasText: name }).click();

/** A card's root and quality, chosen as a reader taps them. */
async function setCard(page, card, root, quality) {
  await card.locator(".cc-root").click();
  await page.locator(".cc-sheet").getByRole("button", { name: root, exact: true }).click();
  await card.locator(".cc-recipe").click();
  const sheet = page.locator(".cc-sheet");
  await sheet.locator(".cc-search").fill(quality);
  await sheet.getByRole("button", { name: new RegExp(`^${quality} `) }).click();
}

/** docs/how-to/write-chord-progressions.md: the home page's four chords, as cards. */
export const CHORD_CARDS = {
  page: "docs/how-to/write-chord-progressions.md",
  field: "keys",
  makes: "C::maj7, A::min9, D::min7, G::13",
  async do(page) {
    await tab(page, "Editor");
    const keys = param(page, "keys");
    await keys.getByRole("button", { name: "build", exact: true }).click();
    for (let i = 0; i < 4; i++) await keys.getByRole("button", { name: "+ chord", exact: true }).click();
    const cards = keys.locator(".harm-build > .cc-card");
    await setCard(page, cards.nth(1), "A", "min9");
    await setCard(page, cards.nth(2), "D", "min7");
    await setCard(page, cards.nth(3), "G", "13");
    await param(page, "chord len").getByRole("button", { name: "w", exact: true }).click();
  },
  async made(page) {
    const keys = param(page, "keys");
    await keys.getByRole("button", { name: "code", exact: true }).click();
    const text = await keys.locator("textarea").inputValue();
    await keys.getByRole("button", { name: "build", exact: true }).click();
    return text;
  },
};

/** docs/how-to/build-percussion-patterns.md: the home page's beat, on the grid. */
export const DRUM_GRID = {
  page: "docs/how-to/build-percussion-patterns.md",
  field: "perc main",
  makes: "eb, eg, ec, eg, ebg, eg, ec, eg",
  async do(page) {
    await tab(page, "Editor");
    const drums = param(page, "perc main");
    await drums.getByRole("button", { name: "grid", exact: true }).click();
    const bar = drums.locator(".seq-bar");
    await bar.getByRole("button", { name: "8th", exact: true }).click();
    await bar.getByRole("button", { name: "8", exact: true }).click();
    const taps = { "Bass Drum 1": [1, 5], "Acoustic Snare": [3, 7], "Closed Hi-Hat": [2, 4, 5, 6, 8] };
    for (const [drum, steps] of Object.entries(taps)) {
      for (const step of steps) {
        await drums.getByRole("button", { name: `${drum} step ${step}`, exact: true }).click();
      }
    }
  },
  async made(page) {
    const drums = param(page, "perc main");
    await drums.getByRole("button", { name: "code", exact: true }).click();
    const text = await drums.locator("input").first().inputValue();
    await drums.getByRole("button", { name: "grid", exact: true }).click();
    return text;
  },
};

/** docs/how-to/create-an-arrangement.md: a song in three sections, in the Song tab, saved.
 *  `made` is the song file it saved, as the engine writes it. */
export const SONG_TAB = {
  page: "docs/how-to/create-an-arrangement.md",
  async do(page) {
    await tab(page, "Song");
    const editor = page.locator(".song-editor");
    const section = (i) => editor.locator(".song-section").nth(i);
    const field = (i, name) => section(i).locator(".song-field", { hasText: name }).locator("input, textarea");
    await editor.locator(".song-title-input").fill("Away and back");
    await section(0).locator(".song-section-name").fill("home");
    await section(0).getByTitle("duplicate").click();
    await section(1).locator(".song-section-name").fill("away");
    await field(1, "chords").fill("E::min7, A::7, D::min7, G::7");
    await section(1).locator("summary", { hasText: "groove" }).click();
    await field(1, "perc pattern").fill("eb,eg,ec,eg,ebg,eg,ec,eg");
    await section(0).getByTitle("duplicate").click();
    await section(1).getByTitle("move down").click();
    await section(2).locator(".song-section-name").fill("home again");
    await section(2).locator(".song-inline-num", { hasText: "×" }).locator("input").fill("1");
    await field(2, "melody").fill("h3 h2 w1");
    await editor.getByRole("button", { name: "▸ Generate & Play" }).click();
    await page.locator(".statustext").getByText("ready").waitFor();
    await tab(page, "Song");
    await editor.getByRole("button", { name: "Save", exact: true }).click();
    await editor.locator(".song-savemsg").getByText("saved as “Away and back”").waitFor();
  },
  async made(page) {
    return page.evaluate(async () => {
      const { songs } = await (await fetch("/api/songs")).json();
      const mine = songs.find((s) => s.user && s.title === "Away and back");
      const { song } = await (await fetch(`/api/songs/${mine.name}/raw`)).json();
      const emitted = await fetch("/api/song/emit", {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ song }) });
      return (await emitted.json()).song_yaml;
    });
  },
};
