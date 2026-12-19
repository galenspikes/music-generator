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
});
