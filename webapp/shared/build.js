// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Says which build a page is. The public site is rebuilt each night from main, and
// .github/workflows/pages.yml writes build.json beside its pages; ./start-webapp answers
// build.json itself (webapp/serve.mjs), as the development build. The instrument imports
// this; on the static pages it fills each element with a data-build attribute, which
// says where build.json is from that page.

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "Nightly build · 24 Dec 2026 · 16ebbe1", "Development build", or "" if it can't tell. */
export function describeBuild(build) {
  if (build?.channel === "development") return "Development build";
  if (build?.channel !== "nightly" || !/^\d{4}-\d\d-\d\d$/.test(build.date ?? "")) return "";
  const [year, month, day] = build.date.split("-").map(Number);
  return `Nightly build · ${day} ${MONTHS[month - 1]} ${year} · ${String(build.commit).slice(0, 7)}`;
}

/** Read build.json at `url` (relative to the page) and describe it. */
export async function buildLabel(url) {
  try {
    const answer = await fetch(url, { cache: "no-store" });
    return answer.ok ? describeBuild(await answer.json()) : "";
  } catch (_) {
    return ""; // offline, or a page opened from a file: say nothing rather than guess
  }
}

for (const element of document.querySelectorAll("[data-build]")) {
  buildLabel(element.dataset.build).then((label) => { element.textContent = label; });
}
