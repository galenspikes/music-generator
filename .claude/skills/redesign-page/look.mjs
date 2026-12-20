// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Picture pages at three widths and count what a newcomer meets.
// Usage: node look.mjs PICTURE_FOLDER PAGE...   (a page is a file or an address)
import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

const e2e = new URL("../../../webapp/e2e/package.json", import.meta.url);
const { chromium } = createRequire(e2e)("@playwright/test");

const [folder, ...pages] = process.argv.slice(2);
if (!pages.length) {
  console.error("Usage: node look.mjs PICTURE_FOLDER PAGE...");
  process.exit(1);
}
mkdirSync(folder, { recursive: true });

const measure = () => {
  const seen = (e) => e.checkVisibility() && e.getBoundingClientRect().width > 0;
  const top = (e) => e.getBoundingClientRect().top;
  const first = [...document.querySelectorAll("button, song-player, audio")].find(seen);
  const links = [...document.querySelectorAll("a[href]")].filter(seen);
  return {
    words: (document.body.innerText.match(/\S+/g) || []).length,
    screens: document.documentElement.scrollHeight / innerHeight,
    press: first && top(first) / innerHeight,
    before: first && links.filter((a) => top(a) < top(first)).length,
    extra: document.documentElement.scrollWidth - innerWidth,
  };
};

const browser = await chromium.launch();
await Promise.all(pages.flatMap((page) => [1280, 390, 320].map(async (width) => {
  const tab = await browser.newPage({ viewport: { width, height: 800 } });
  const errors = new Set();
  tab.on("pageerror", (error) => errors.add(error.message));
  await tab.goto(/^https?:/.test(page) ? page : pathToFileURL(path.resolve(page)).href);
  await tab.waitForTimeout(1000);
  const name = page.replace(/^https?:\/\//, "").replace(/\W+/g, "-").replace(/^-|-$/g, "");
  await tab.screenshot({ path: path.join(folder, `${name}-${width}.png`), fullPage: true });
  const m = await tab.evaluate(measure);
  const press = m.press === undefined ? "nothing to press"
    : `first thing to press ${m.press.toFixed(1)} screens down, after ${m.before} links`;
  console.log(`${page} ${width}: ${m.words} words, ${m.screens.toFixed(1)} screens, ${press}`
    + (m.extra > 0 ? `, ${m.extra}px WIDER THAN THE SCREEN` : "")
    + (errors.size ? `, ERRORS: ${[...errors].join("; ")}` : ""));
})));
await browser.close();
