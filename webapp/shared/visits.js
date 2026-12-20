// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Counts visits to the public site, and what people do in the apps, with
// GoatCounter. Both apps import this; pages.yml copies it next to the static
// pages. Anywhere but the public site it does nothing.
//
// This is everything that's sent. GoatCounter's own script isn't used because
// it also sends the page's title and the query in its address.

const SITE = "galenspikes.github.io";
const COUNTER = "https://capricorn.goatcounter.com/count";
const OPT_OUT = "mg_not_counted";

/** What the footers say is counted (tests/test_site_pages.py holds every page to it). */
export const WHAT_IS_COUNTED =
  "The public site counts visits (country, browser and the site you came from) and whether " +
  "something was played, saved or downloaded. Never your music, titles or settings.";
export const TELL_ME_URL =
  "https://github.com/galenspikes/music-generator/discussions/categories/show-and-tell";

const page = () => location.pathname.replace("/music-generator/", "/").replace(/index\.html$/, "");

function send(params) {
  try {
    if (location.hostname !== SITE || navigator.webdriver || localStorage.getItem(OPT_OUT)) return;
    navigator.sendBeacon(`${COUNTER}?${new URLSearchParams(params)}`);
  } catch (_) { /* storage or beacons are blocked: that visitor isn't counted */ }
}

const counted = new Set();

/** Count that someone "played", "saved" or "downloaded", once per visit. */
export function count(action) {
  if (counted.has(action)) return;
  counted.add(action);
  send({ p: `${action} ${page()}`, e: "true" });
}

// Opening any page with #dont-count-me leaves this browser out; #count-me undoes it.
function chooseWhetherCounted() {
  if (location.hash === "#dont-count-me") {
    localStorage.setItem(OPT_OUT, "1");
    alert("Your visits from this browser won't be counted. Open #count-me to change that.");
  } else if (location.hash === "#count-me") {
    localStorage.removeItem(OPT_OUT);
    alert("Your visits from this browser are counted again.");
  }
}

chooseWhetherCounted();
addEventListener("hashchange", chooseWhetherCounted);
const cameFrom = document.referrer.split("?")[0];
send({ p: page(), ...(cameFrom && !cameFrom.includes(SITE) && { r: cameFrom }) });
