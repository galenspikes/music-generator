// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The public home page (site/): its story plays, and fits a phone.
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { gzipSync } from "node:zlib";
import { bootApp, expect, FONT, systemFonts, test } from "./fixtures.mjs";

test.describe("home page", () => {
  test("every stop plays, one at a time, and stops when pressed again", async ({ page }) => {
    await page.goto("/");
    const buttons = page.locator(".way > button");
    await expect(buttons).toHaveCount(5);
    const playing = () => page.locator("song-player").evaluateAll(
      (players) => players.flatMap((p) => (p.playing ? [p.src] : [])));
    const files = await buttons.evaluateAll((all) => all.map((b) => b.dataset.midi));
    expect(new Set(files).size).toBe(5);
    for (let i = 0; i < 5; i++) {
      await buttons.nth(i).click();
      await expect(buttons.nth(i)).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
      expect(await playing()).toEqual([files[i]]);
      await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(1);
    }
    await buttons.nth(4).click();
    await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(0);
    expect(await playing()).toEqual([]);
  });

  test("pressing another stop while one loads plays only the last", async ({ page }) => {
    await page.goto("/");
    const buttons = page.locator(".way > button");
    for (const i of [1, 2, 3]) await buttons.nth(i).click();
    await expect(buttons.nth(3)).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
    await page.waitForTimeout(1500); // for the others to have loaded too
    await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(1);
    expect(await page.locator("song-player").evaluateAll((players) => players.map((p) => [p.playing, p.src])))
      .toEqual([[true, await buttons.nth(3).getAttribute("data-midi")]]);
  });

  test("nothing is wider than a phone, open or closed", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/");
    await page.locator("details").evaluateAll((all) => all.forEach((d) => { d.open = true; }));
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  });

  test("the story's text is never narrower on a wider screen", async ({ page }) => {
    // From 701 px the trip took 380 px whatever the width, and the text fell from 565 to 233.
    // It gives up room only to the page's margins, which grow at 701.
    await page.goto("/");
    let before = 0;
    for (const width of [320, 390, 600, 700, 701, 768, 834, 879, 880, 900, 1024, 1280]) {
      await page.setViewportSize({ width, height: 800 });
      const margin = (await page.locator(".hero .btn").first().boundingBox()).x;
      const now = await page.locator(".stop-text p").first().evaluate((e) => e.getBoundingClientRect().width);
      expect(now + 2 * margin, `at ${width}`).toBeGreaterThanOrEqual(before - 1);
      before = now + 2 * margin;
    }
  });

  test("the line runs on unbroken where one stop's piece meets the next", async ({ page }) => {
    // Each piece ended flat, square to the slanting line, and every join showed a hairline.
    for (const width of [390, 1024]) {
      await page.setViewportSize({ width, height: 800 });
      await page.goto("/");
      const joins = await page.locator(".way").evaluateAll((all) => all.slice(1).map((e) => {
        const box = e.getBoundingClientRect();
        return { x: box.left, y: box.top + scrollY, width: box.width };
      }));
      for (const [i, join] of joins.entries()) {
        await page.evaluate((y) => scrollTo(0, y - 300), join.y);
        const top = await page.evaluate((y) => y - scrollY, join.y);
        const picture = await page.screenshot({ clip: { x: join.x, y: top - 6, width: join.width, height: 12 } });
        // How much of the line each row of pixels holds: amber is red, not blue; grey is both.
        const rows = await page.evaluate(async (png) => {
          const image = new Image();
          image.src = `data:image/png;base64,${png}`;
          await image.decode();
          const canvas = new OffscreenCanvas(image.width, image.height).getContext("2d");
          canvas.drawImage(image, 0, 0);
          const pixels = canvas.getImageData(0, 0, image.width, image.height).data;
          return Array.from({ length: image.height }, (_, row) => {
            let amber = 0;
            for (let x = 0; x < image.width; x++) {
              const at = (row * image.width + x) * 4;
              amber += Math.max(0, pixels[at] - pixels[at + 2]);
            }
            return amber;
          });
        }, picture.toString("base64"));
        const usual = [...rows].sort((a, b) => a - b)[rows.length >> 1];
        expect(Math.min(...rows) / usual, `the join below stop ${i + 1}, at ${width}`).toBeGreaterThan(0.8);
      }
    }
  });

  test("the trip keeps the page's margin and its distance from the text, and so does what loads", async ({ page }) => {
    await page.context().route(FONT, () => {}); // the sounds never come: it says it's loading
    for (const width of [320, 390, 700, 701, 768, 879, 880, 1024]) {
      await page.setViewportSize({ width, height: 800 });
      await page.goto("/");
      const margin = (await page.locator(".hero .btn").first().boundingBox()).x;
      const first = page.locator(".way > button").first();
      await first.click();
      await expect(page.locator(".loading-text")).toBeVisible();
      for (const what of [".way > button", ".arrived", ".loading-text"]) {
        for (const box of await page.locator(what).evaluateAll((all) => all.map((e) => e.getBoundingClientRect().toJSON()))) {
          expect(box.left, `${what} at ${width}`).toBeGreaterThanOrEqual(margin);
          expect(box.right, `${what} at ${width}`).toBeLessThanOrEqual(width - margin);
        }
      }
      const text = (await page.locator(".stop-text").first().boundingBox()).x;
      for (const right of await page.locator(".way > button").evaluateAll((all) => all.map((e) => e.getBoundingClientRect().right))) {
        expect(right, `a button at ${width}`).toBeLessThanOrEqual(text - 8);
      }
    }
  });

  test("the sounds load at the first press, and say so if they don't", async ({ page }) => {
    let asked = 0;
    // (A failure is a 203: no error in the console, like a page a hotel's wifi sends instead.)
    await page.context().route(FONT, (route) => (++asked === 1
      ? route.fulfill({ status: 203, body: "not a SoundFont" }) : route.continue()));
    await page.goto("/");
    await page.waitForTimeout(1000);
    expect(asked).toBe(0);
    const first = page.locator(".way > button").first();
    await first.click();
    await expect(page.locator("#sound-problem")).toBeVisible();
    await expect(page.locator(".way > button[aria-pressed=true]")).toHaveCount(0);
    await first.click(); // what came instead wasn't kept
    await expect(first).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
    await expect(page.locator("#sound-problem")).toBeHidden();
  });

  test("how much of the sounds is here counts to 100%, from a server that compresses them", async ({ page }) => {
    // GitHub Pages sends the SoundFont gzipped, and says the gzipped length: the count went
    // on to 112%. This server sends it the same way, and the page is sent there for it.
    const font = await readFile(new URL("../../frontend/dist/sound/MuseScore_General.sf3", import.meta.url));
    const packed = gzipSync(font, { level: 1 });
    const server = createServer((_, answer) => {
      answer.writeHead(200, { "content-encoding": "gzip", "content-length": packed.length,
                              "access-control-allow-origin": "*" });
      answer.end(packed);
    });
    await new Promise((listening) => server.listen(0, "127.0.0.1", listening));
    try {
      const there = `http://127.0.0.1:${server.address().port}/MuseScore_General.sf3`;
      await page.context().route(FONT, (route) => route.fulfill({ status: 302, headers: { location: there } }));
      await page.goto("/");
      await page.evaluate(() => {
        window.counted = [];
        new MutationObserver(() => {
          const percent = document.querySelector(".loading-text")?.textContent.match(/(\d+)%/);
          if (percent) window.counted.push(Number(percent[1]));
        }).observe(document.body, { subtree: true, childList: true, characterData: true });
      });
      const first = page.locator(".way > button").first();
      await first.click();
      await expect(first).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
      const counted = await page.evaluate(() => window.counted);
      expect(counted.length).toBeGreaterThan(0);
      expect(Math.max(...counted)).toBe(100);
    } finally {
      server.close();
    }
  });

  test("the instrument doesn't download the sounds again", async ({ page }) => {
    let asked = 0;
    await page.context().route(FONT, (route) => { asked += 1; return route.continue(); });
    await page.goto("/");
    const first = page.locator(".way > button").first();
    await first.click();
    await expect(first).toHaveAttribute("data-state", "playing", { timeout: 60_000 });
    await expect.poll(() => page.evaluate(async () => (await (await caches.open("soundfonts")).keys()).length)).toBe(1);
    await bootApp(page, "/app/");
    await expect.poll(() => page.locator("song-player").first().evaluate(
      (el) => !/loading|didn't/.test(el.querySelector(".say").textContent)), { timeout: 60_000 }).toBe(true);
    expect(asked).toBe(1);
  });

  test("says it's the development build, where the public site says which nightly", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("footer .build")).toHaveText("Development build");
  });
});

test("every page's footer links to Galen's site, once", async ({ page }) => {
  const link = page.locator('footer a[href="https://galenspikes.github.io/"]');
  for (const address of ["/", "/chords.html", "/app/"]) {
    await (address === "/app/" ? bootApp(page, address) : page.goto(address));
    await expect(link, address).toHaveText("Galen Spikes");
  }
  // and so does the instrument's byline, at the top
  await expect(page.locator(".byline a")).toHaveAttribute("href", "https://galenspikes.github.io/");
});

test.describe("chord reference", () => {
  const player = (page) => page.locator("song-player");
  const notes = async (page) => (await player(page).evaluate((el) => el.notes))
    .map((n) => [n.pitch, +n.start.toFixed(3), +n.end.toFixed(3)]);
  const playing = (page) => player(page).evaluate((el) => el.playing);

  test("every button plays on the instrument's sound, the arpeggio upwards", async ({ page }) => {
    const starts = []; // when each piece of sound starts, on the audio clock
    await page.exposeFunction("started", (when) => starts.push(when));
    await page.addInitScript(() => {
      const start = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = function (when, ...rest) {
        if (this.buffer.numberOfChannels === 2) window.started(when);
        return start.call(this, when, ...rest);
      };
    });
    await page.goto("/chords.html#messiaen_resonance_pc"); // the one whose notes aren't written lowest first
    const up = [48, 50, 52, 54, 55, 57, 58];
    expect((await page.evaluate(() => window.__chords())).voiced).toEqual(up);

    await page.locator("#p-arp").click();
    await expect.poll(() => starts.length, { timeout: 60_000 }).toBeGreaterThan(0);
    expect(await notes(page)).toEqual(up.map((p, i) => [p, +(i * 0.175).toFixed(3), +(i * 0.175 + 0.42).toFixed(3)]));
    await expect.poll(() => playing(page)).toBe(false); // it ends by itself

    await page.locator("#p-strike").click();
    await expect.poll(() => playing(page)).toBe(true);
    expect(await notes(page)).toEqual(up.map((p) => [p, 0, 0.55]));

    const before = starts.length;
    await page.locator("#p-loop").click();
    await expect(page.locator("#p-loop")).toHaveClass(/\bon\b/);
    expect(await player(page).evaluate((el) => el.loop)).toBeCloseTo(7 * 0.175);
    await expect.poll(() => player(page).evaluate((el) => el.playing && el.currentTime)).toBeGreaterThan(0);
    // Past where once through ends, room and all (seven seconds in), it is still going.
    await expect.poll(() => starts.at(-1) - starts[before], { timeout: 15_000 }).toBeGreaterThan(7);
    await page.locator("#p-loop").click(); // pressed again, it stops
    expect(await playing(page)).toBe(false);
    await expect(page.locator(".pbtn.on")).toHaveCount(0);

    await page.locator("#p-sustain").click();
    await expect(page.locator("#p-sustain")).toHaveClass(/\bon\b/);
    await expect.poll(() => player(page).evaluate((el) => el.currentTime), { timeout: 10_000 }).toBeGreaterThan(2);
    await page.locator("#p-stop").click();
    expect(await playing(page)).toBe(false);
    await expect(page.locator(".pbtn.on")).toHaveCount(0);
  });

  test("keeps a margin at both sides, on a phone and a small laptop", async ({ page }) => {
    for (const width of [390, 1024]) {
      await page.setViewportSize({ width, height: 800 });
      await page.goto("/chords.html");
      for (const what of [".chd-nav-brand", ".chd-nav-cta", ".brand-name", "#rootknob", ".manual-intro"]) {
        const box = await page.locator(what).boundingBox();
        expect(box.x, `${what} at ${width}`).toBeGreaterThanOrEqual(22);
        expect(box.x + box.width, `${what} at ${width}`).toBeLessThanOrEqual(width - 22);
      }
    }
    // and its way to the instrument is called that, as everywhere else
    await expect(page.locator(".chd-nav-cta")).toHaveText("Instrument →");
  });

  test("the sounds load at the first press, and say so if they don't", async ({ page }) => {
    let asked = 0;
    await page.context().route(FONT, (route) => (++asked === 1
      ? route.fulfill({ status: 203, body: "not a SoundFont" }) : route.continue()));
    await page.goto("/chords.html");
    await page.waitForTimeout(1000);
    expect(asked).toBe(0);
    await page.locator("#p-strike").click();
    await expect(page.locator("#p-say")).toContainText("Couldn’t load the sounds");
    await page.locator("#p-strike").click(); // what came instead wasn't kept
    await expect.poll(() => playing(page), { timeout: 60_000 }).toBe(true);
    await expect(page.locator("#p-say")).toBeEmpty();
  });
});

// Tabs and bookmarks showed the browser's blank page: there was no icon anywhere.
test("every page has the icon, the amber diamond from the shared files", async ({ page, request }) => {
  const icon = await readFile(new URL("../../shared/icon.svg", import.meta.url));
  for (const url of ["/", "/chords.html", "/live.html", "/app/"]) {
    await page.goto(url);
    const href = await page.locator('link[rel="icon"]').evaluateAll((all) => all.map((e) => e.href));
    expect(href, url).toHaveLength(1);
    const answer = await request.get(href[0]);
    expect(answer.headers()["content-type"], url).toContain("image/svg+xml");
    expect(Buffer.compare(await answer.body(), icon), url).toBe(0);
  }
});

// The chord page's stop was "■" to a screen reader. Its index's "7", "9" and "13" are
// recipes' names, so a name may be a number; it may not be a symbol alone.
test("every button on the site's pages says what it does, not only a symbol", async ({ page }) => {
  for (const url of ["/", "/chords.html", "/live.html"]) {
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    const tree = await page.locator("body").ariaSnapshot();
    const wordless = tree.split("\n").map((line) => line.match(/^\s*- button "?([^"\[:]*)"?/)?.[1])
      .filter((name) => name !== undefined && !/[\p{L}\p{N}]/u.test(name));
    expect(wordless, url).toEqual([]);
  }
  await page.goto("/chords.html");
  await expect(page.getByRole("button", { name: "Stop", exact: true })).toHaveCount(1);
});

// The small engraved labels (--engrave-dim: the tabs not chosen, the words under the knobs,
// a switch's other settings, the chord page's headings) were 2.9 to 3.9 to 1 on the metal
// they sit on, and those in --muted ("Steps", "Tempo") about 4.1. Small text wants 4.5.
// Measured on the pixels behind each, since the metal is a gradient: one of each kind, its
// text hidden, the commonest colour in its box.
test("the small labels in the dim colours stand out 4.5 to 1 from what's behind them", async ({ page }) => {
  const lum = ([r, g, b]) => [r, g, b].map((x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; })
    .reduce((sum, x, i) => sum + x * [0.2126, 0.7152, 0.0722][i], 0);
  const faint = [];
  let checked = 0;
  for (const [url, tabs] of [["/app/", ["Listen", "Library", "Song", "Editor"]], ["/chords.html", [null]]]) {
    if (url === "/app/") await bootApp(page, url); else await page.goto(url);
    for (const tab of tabs) {
      if (tab) await page.locator(".tabbar .tab", { hasText: tab }).click();
      await page.mouse.move(0, 0); // no tab lit by the pointer
      // A tab fades to its colours: measured mid-fade, the chosen one is neither.
      await page.waitForFunction(() => !document.getAnimations().some((a) => a instanceof CSSTransition));
      const kinds = await page.evaluate((names) => {
        const dim = new Map(names.map((name) => {
          const probe = document.createElement("i");
          probe.style.color = `var(${name})`;
          document.body.append(probe);
          const color = getComputedStyle(probe).color;
          probe.remove();
          return [color, name];
        }));
        const seen = new Map();
        for (const el of document.querySelectorAll("[data-probe]")) el.removeAttribute("data-probe");
        for (const el of document.querySelectorAll("body *")) {
          const style = getComputedStyle(el);
          if (!dim.has(style.color) || !el.checkVisibility() || el.closest("[disabled], .idle")) continue;
          if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
          const kind = `${dim.get(style.color)} ${el.className || el.tagName} ${style.fontSize}`;
          if (seen.has(kind)) continue;
          seen.set(kind, el.textContent.trim().slice(0, 20));
          el.dataset.probe = seen.size;
        }
        return [...seen.entries()];
      }, ["--engrave-dim", "--muted"]);
      for (const [i, [kind, text]] of kinds.entries()) {
        const el = page.locator(`[data-probe="${i + 1}"]`);
        // The box of the page where it is: a picture of the element itself waits for it to
        // be still, and a folded or clipped one never is.
        const { clip, color } = await el.evaluate((e) => {
          e.scrollIntoView({ block: "center" });
          // Its colour, read before it's hidden: a button fades to its colours, so just
          // after the text is put back it can still read as transparent black.
          const color = getComputedStyle(e).color;
          e.style.setProperty("color", "transparent", "important");
          const r = e.getBoundingClientRect();
          return { color, clip: { x: Math.max(0, r.x), y: Math.max(0, r.y), width: Math.min(r.width, innerWidth - r.x), height: Math.min(r.height, innerHeight - r.y) } };
        });
        const shot = clip.width >= 2 && clip.height >= 2 ? (await page.screenshot({ clip })).toString("base64") : null;
        await el.evaluate((e) => e.style.removeProperty("color"));
        if (!shot) continue;
        const behind = await page.evaluate(async (png) => {
          const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${png}`)).blob());
          const canvas = new OffscreenCanvas(image.width, image.height);
          const pen = canvas.getContext("2d");
          pen.drawImage(image, 0, 0);
          const px = pen.getImageData(0, 0, image.width, image.height).data;
          const count = new Map();
          for (let p = 0; p < px.length; p += 4) { const k = `${px[p]},${px[p + 1]},${px[p + 2]}`; count.set(k, (count.get(k) || 0) + 1); }
          return [...count.entries()].sort((a, b) => b[1] - a[1])[0][0].split(",").map(Number);
        }, shot);
        const fore = color.match(/\d+/g).map(Number);
        const [hi, lo] = [lum(fore), lum(behind)].sort((a, b) => b - a);
        const ratio = Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
        checked++;
        if (ratio < 4.5) faint.push(`${url} ${tab ?? ""} ${kind} "${text}": ${ratio}`);
      }
    }
  }
  expect(checked).toBeGreaterThan(5);
  expect(faint).toEqual([]);
});

// A missing address showed GitHub's own "Page not found".
test("an address that isn't there says so on the site's own page, with the ways on", async ({ browser, baseURL }) => {
  // Its own page: the browser logs each 404 as an error, which the usual page fails on.
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  for (const url of ["/no-such-page", "/app/no/such/thing", "/chords/maj7/"]) {
    const failed = [];
    page.on("response", (answer) => { if (answer.status() >= 400 && answer.request().resourceType() !== "document") failed.push(answer.url()); });
    const answer = await page.goto(new URL(url, baseURL).href);
    expect(answer.status(), url).toBe(404);
    await expect(page.locator("h1"), url).toHaveText("There’s no page here.");
    // Its theme, styles, icon and scripts come from the site's top, however deep the address.
    await page.waitForLoadState("networkidle");
    expect(failed, url).toEqual([]);
    expect(await page.locator("link[rel=stylesheet]").evaluateAll((all) => all.map((l) => !!l.sheet)), url).toEqual([true, true]);
    const ways = await page.locator("main a").evaluateAll((all) => all.map((a) => new URL(a.href).pathname));
    expect(ways, url).toEqual(["/music-generator/app/", "/music-generator/index.html", "/music-generator/docs/"]);
    page.removeAllListeners("response");
  }
  expect(errors).toEqual([]);
  await page.close();
});

// Plex has none of ◇ → ♭ ↻ and the like: they come with the pages (tools/symbol_font.py).
test("every symbol on the site's pages is drawn in a font it comes with", async ({ page }) => {
  for (const url of ["/", "/chords.html", "/live.html"]) {
    await page.goto(url);
    const { checked, found } = await systemFonts(page);
    expect(found, url).toEqual([]);
    expect(checked, url).toBeGreaterThan(0);
  }
});

test.describe("live page", () => {
  test("loads here, from the instrument's engine beside it", async ({ page }) => {
    // It asked for /music-generator/app/, the public site's address, and said "Engine error".
    await page.goto("/live.html");
    await expect(page.locator("#status")).toHaveText("Ready", { timeout: 150_000 });
    await expect(page.locator("#go")).toBeEnabled();
  });

  test("its top bar fits a phone, while it loads and whatever it says", async ({ page }) => {
    await page.context().route("**/pyodide.mjs", () => {}); // the engine never comes
    await page.setViewportSize({ width: 320, height: 640 });
    await page.goto("/live.html");
    const status = page.locator("#status");
    await expect(status).toHaveText("Loading the Python runtime…");
    for (const said of [null, "The sounds didn't load. Press Play to try again."]) { // the longest
      if (said) await status.evaluate((e, text) => { e.textContent = text; }, said);
      for (const box of await page.locator("#bar > *").evaluateAll((all) => all.map((e) => e.getBoundingClientRect().toJSON()))) {
        expect(box.left, said ?? "loading").toBeGreaterThanOrEqual(12);
        expect(box.right, said ?? "loading").toBeLessThanOrEqual(320 - 12);
      }
    }
  });

  // It once had a copy of how the engine starts, in a worker of its own, which could drift
  // from the instrument's.
  test("starts the instrument's engine, not a copy of its own", async ({ page }) => {
    const workers = [];
    page.on("worker", (worker) => workers.push(worker.url()));
    await page.goto("/live.html");
    await expect(page.locator("#status")).toHaveText("Ready", { timeout: 150_000 });
    const engines = workers.filter((url) => !url.includes("/sound/")); // not the synth's
    expect(engines).toHaveLength(1);
    expect(engines[0]).toMatch(/\/app\/assets\/engine-worker-[\w-]+\.js$/);
  });

  test("plays on the instrument's synth, each take where the one before ends", async ({ page }) => {
    // Takes of 4 seconds, so that three come round quickly.
    await page.route("**/live.html", async (route) => {
      const html = await (await route.fetch()).text();
      await route.fulfill({ body: html.replace("seconds: 40,", "seconds: 4,"),
                            headers: { "content-type": "text/html; charset=utf-8" } });
    });
    // It once played its own oscillators and noise, not the shared FluidSynth.
    await page.addInitScript(() => {
      window.__oscillators = 0;
      const make = BaseAudioContext.prototype.createOscillator;
      BaseAudioContext.prototype.createOscillator = function () { window.__oscillators++; return make.call(this); };
      window.OscillatorNode = class extends OscillatorNode {
        constructor(...a) { super(...a); window.__oscillators++; } };
    });
    await page.goto("/live.html");
    await expect(page.locator("#go")).toBeEnabled({ timeout: 150_000 });
    await page.locator("#go").click();
    await expect(page.locator("#status")).toHaveText("Playing", { timeout: 60_000 });
    await expect.poll(() => page.evaluate(() => playing.length), { timeout: 60_000 }).toBeGreaterThanOrEqual(3);
    const takes = await page.evaluate(async () => {
      const { audio } = await import("./app/sound/player.js");
      const now = audio().currentTime;
      return playing.map(({ player, at, length }) => (
        { at, length, heard: player.currentTime, expected: Math.min(Math.max(0, now - at), length),
          notes: player.notes.length }));
    });
    for (let i = 1; i < takes.length; i++) expect(takes[i].at).toBeCloseTo(takes[i - 1].at + takes[i - 1].length, 6);
    for (const take of takes) {
      expect(take.notes).toBeGreaterThan(0);
      expect(Math.abs(take.heard - take.expected)).toBeLessThan(0.01); // it started at its time
    }
    expect(await page.evaluate(() => window.__oscillators)).toBe(0);
    await expect(page.locator("song-player")).toHaveCount(takes.length);
  });
});
