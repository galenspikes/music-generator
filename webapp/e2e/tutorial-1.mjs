// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Tutorial 1 (docs/tutorials/instrument-1-leave-home.md), step by step, done as a reader
// does it. tests/tutorial.spec.mjs checks each step against the home page's music;
// pictures.mjs takes the tutorial's pictures along the way.

export const param = (page, name) =>
  page.locator(".param", { has: page.locator(".param-label").getByText(name, { exact: true }) });
const tab = (page, name) => page.locator(".tabbar .tab", { hasText: name }).click();
// A text field takes its value when you leave it.
const type = async (field, text) => { await field.fill(text); await field.press("Tab"); };
const knob = async (page, name, value) => {
  await param(page, name).locator(".knob-val").click();
  await type(param(page, name).locator("input"), String(value));
};

/** Each step, with the home page stop it makes (site/assets/midi/<stop>.mid). */
export const STEPS = [
  { stop: "story_home", async do(page) {
    await page.getByRole("button", { name: /Start at home/ }).click();
    await tab(page, "Editor");
    await param(page, "seed").locator("input").fill("7");
    await param(page, "seconds").locator("input[type=range]").fill("32");
  } },
  { stop: "story_chords", async do(page) {
    await type(param(page, "keys").locator("textarea"), "C::maj7, A::min9, D::min7, G::13");
    await param(page, "chord len").getByRole("button", { name: "w", exact: true }).click();
  } },
  { stop: "story_drums", async do(page) {
    await type(param(page, "perc main").locator("input, textarea").first(), "eb,eg,ec,eg,ebg,eg,ec,eg");
    await param(page, "bass style").locator("select").selectOption("octaves");
  } },
  { stop: "story_interrupters", async do(page) {
    const motifs = param(page, "perc interrupters");
    for (const motif of ["sc,sc,sc,sc,eb,ec,ebg,eg,qc", "eb,ei,ec,sb,sb,ss,ss,st,su,ec,ei"]) {
      await motifs.getByRole("button", { name: "+ motif" }).click();
      await type(motifs.locator(".perc-row input, .perc-row textarea").last(), motif);
    }
    await knob(page, "perc fill rate", 0.5);
  } },
  { stop: "story_voices", async do(page) {
    await param(page, "bass style").locator("select").selectOption("walking");
    await param(page, "satb style").getByRole("button", { name: "counterpoint", exact: true }).click();
    await knob(page, "swing", 0.3);
  } },
];
