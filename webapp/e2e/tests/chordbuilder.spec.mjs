// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// ChordBuilder (/chordbuilder/), running its engine in the browser.
import { bootApp, expect, test } from "./fixtures.mjs";

const statusLine = (page) => page.getByText(/\d+ chords? · /).first();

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
});
