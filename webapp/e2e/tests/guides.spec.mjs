// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The how-to guides' recipes work: done in the instrument as the guide says
// (../guides.mjs), each makes the text its guide shows.
import { readFile } from "node:fs/promises";
import { CHORD_CARDS, DRUM_GRID, SONG_TAB } from "../guides.mjs";
import { bootApp, expect, test } from "./fixtures.mjs";

const guide = (recipe) => readFile(new URL(`../../../${recipe.page}`, import.meta.url), "utf-8");

for (const recipe of [CHORD_CARDS, DRUM_GRID]) {
  test(`${recipe.page} makes ${recipe.makes}`, async ({ page }) => {
    expect(await guide(recipe)).toContain(`\`${recipe.makes}\``);
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: /Start at home/ }).click();
    await recipe.do(page);
    await expect.poll(() => recipe.made(page)).toBe(recipe.makes);
  });
}

test(`${SONG_TAB.page} saves the song file it shows`, async ({ page }) => {
  await bootApp(page, "/app/");
  await page.getByRole("button", { name: /Start at home/ }).click();
  await SONG_TAB.do(page);
  const file = await SONG_TAB.made(page);
  expect(file).toContain("name: home again");
  expect(await guide(SONG_TAB)).toContain("```yaml\n" + file + "```");
});

test("the guides' pictures show in the Docs tab too", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("mg_seen_welcome", "1"));
  await bootApp(page, "/app/");
  await page.locator(".tabbar .tab", { hasText: "Docs" }).click();
  for (const title of ["How to write chord progressions", "How to build percussion patterns",
                       "How to create an arrangement", "How to shape the voices and bass"]) {
    await page.getByText(title, { exact: true }).click();
    const picture = page.locator(".doc-md img");
    await expect(picture).toHaveCount(1);
    await expect.poll(() => picture.evaluate((img) => img.complete && img.naturalWidth > 0)).toBe(true);
  }
});
