// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The chord-token grammar as the editors see it: one top-level token of a chart
// (root[:inversion][:recipe][/bass][*N], or a [a, b, c]*N group) as a block to
// edit, and back to text (docs/reference/token-grammar.md). Only the text: what
// a chord *is* (its notes, a bad recipe) comes from the engine, /api/parse-keys.
// Both web apps read and write chords through this module.

export const ROOTS = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"];

/** The recipe of a bare root (`C`, no colon): the engine picks its chord from
 *  the chord families. A bare minor root (`Cm`) draws their minor chords. */
export const BARE = "(bare)";
export const BARE_MINOR = "(bare minor)";
export const isBare = (recipe) => recipe === BARE || recipe === BARE_MINOR;
/** The recipe a chord plays with colons: a bare root's plain triad, or itself. */
export const plainRecipe = (recipe) => ({ [BARE]: "maj", [BARE_MINOR]: "min" })[recipe] || recipe;

// A stable id per block (not part of the grammar), so state kept per chord, like
// which one is ringing, survives reordering instead of following an array index.
let nextId = 1;
export const makeId = () => nextId++;

/** The chart's top-level tokens: split at commas outside [ ]. */
export function splitTopLevel(s) {
  const out = [];
  let depth = 0,
    cur = "";
  for (const ch of s) {
    if (ch === "[") {
      depth++;
      cur += ch;
    } else if (ch === "]") {
      depth--;
      cur += ch;
    } else if (ch === "," && depth === 0) {
      out.push(cur.trim());
      cur = "";
    } else cur += ch;
  }
  if (cur.trim()) out.push(cur.trim());
  return out;
}

const raw = (text) => ({ kind: "raw", text, id: makeId() });

function parseChordToken(text) {
  let s = text.trim();
  let rep = 1;
  const star = s.lastIndexOf("*");
  if (star !== -1) {
    const n = parseInt(s.slice(star + 1), 10);
    if (!isNaN(n)) {
      rep = n;
      s = s.slice(0, star);
    }
  }
  let bass = null;
  const slash = s.indexOf("/");
  if (slash !== -1) {
    bass = s.slice(slash + 1).trim();
    s = s.slice(0, slash);
  }
  const seg = s.split(":");
  const m = (seg[0] || "").trim().match(/^([A-Ga-g][#b]?)(m|min)?$/);
  if (!m) return raw(text);
  const recipe = (seg[2] || "").trim();
  return {
    kind: "chord",
    id: makeId(),
    root: m[1][0].toUpperCase() + (m[1][1] || ""),
    // With colons and no recipe it's the plain triad; a bare root is BARE, or
    // BARE_MINOR with its m.
    recipe: recipe || (seg.length > 1 ? (m[2] ? "min" : "maj") : m[2] ? BARE_MINOR : BARE),
    inv: (seg[1] || "").trim(),
    bass: bass || "",
    rep,
  };
}

/** One top-level token as a block: a chord, a group ({ chords, rep, text }), or
 *  raw text it can't place, kept exactly as written. Groups don't nest. */
export function parseToken(text) {
  const s = text.trim();
  if (s === "") return raw(text);
  if (!s.startsWith("[")) return parseChordToken(s);
  const close = s.lastIndexOf("]");
  if (close === -1) return raw(text);
  const rest = s.slice(close + 1).trim();
  let rep = 1;
  if (rest !== "") {
    const m = rest.match(/^\*(\d+)$/);
    if (!m) return raw(text);
    rep = parseInt(m[1], 10);
  }
  const chords = s.slice(1, close).split(",").map((t) => t.trim()).filter(Boolean).map(parseChordToken);
  if (chords.length === 0) return raw(text);
  return { kind: "group", id: makeId(), rep, chords, text: s };
}

/** A block as text. A group always has its count, ×1 too; an emptied group is "". */
export function serializeToken(b) {
  if (b.kind === "raw") return b.text;
  if (b.kind === "group") {
    return b.chords.length ? `[${b.chords.map(serializeToken).join(", ")}]*${b.rep}` : "";
  }
  // A bare root can't have an inversion or a bass note: those need the colons,
  // which make it a chord with a quality, a plain triad.
  const bare = isBare(b.recipe) && b.inv === "" && !b.bass;
  let s = bare ? b.root + (b.recipe === BARE_MINOR ? "m" : "") : `${b.root}:${b.inv}:${plainRecipe(b.recipe)}`;
  if (b.bass) s += `/${b.bass}`;
  if (b.rep && b.rep > 1) s += `*${b.rep}`;
  return s;
}

/** Every block as text, in order. */
export const blocksToKeys = (blocks) => blocks.map(serializeToken).join(", ");

/** What the engine made of each block and of each chord in a group, by block id:
 *  `segments` from /api/parse-keys, for the chart these blocks write. An emptied
 *  group writes nothing, so it has no segment. */
export function segmentsById(blocks, segments) {
  return new Map(
    blocks.filter(serializeToken).flatMap((b, i) => [
      [b.id, segments[i]],
      ...(b.kind === "group" ? b.chords.map((c, j) => [c.id, segments[i]?.chords?.[j]]) : []),
    ])
  );
}
