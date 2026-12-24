// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The how-to guides' recipes work: done in the instrument as the guide says
// (../guides.mjs), each makes the text its guide shows.
import { readFile } from "node:fs/promises";
import { CHORD_CARDS, DRUM_GRID } from "../guides.mjs";
import { bootApp, expect, test } from "./fixtures.mjs";

for (const recipe of [CHORD_CARDS, DRUM_GRID]) {
  test(`${recipe.page} makes ${recipe.makes}`, async ({ page }) => {
    const guide = await readFile(new URL(`../../../${recipe.page}`, import.meta.url), "utf-8");
    expect(guide).toContain(`\`${recipe.makes}\``);
    await bootApp(page, "/app/");
    await page.getByRole("button", { name: /Start at home/ }).click();
    await recipe.do(page);
    await expect.poll(() => recipe.made(page)).toBe(recipe.makes);
  });
}

test("the guides' pictures show in the Docs tab too", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("mg_seen_welcome", "1"));
  await bootApp(page, "/app/");
  await page.locator(".tabbar .tab", { hasText: "Docs" }).click();
  for (const title of ["How to write chord progressions", "How to build percussion patterns"]) {
    await page.getByText(title, { exact: true }).click();
    const picture = page.locator(".doc-md img");
    await expect(picture).toHaveCount(1);
    await expect.poll(() => picture.evaluate((img) => img.complete && img.naturalWidth > 0)).toBe(true);
  }
});
