// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// A drum pattern for the step grid: read from its tokens, changed one hit at a
// time, and written back. Whatever a change doesn't touch stays as it was
// written: lengths, accents, chances.
//
// A pattern is a list of steps that follow on from each other,
// { at, beats, hits: [{ letter, mods }] }, with times in beats (binary
// fractions, so they compare exactly). A step without hits is a rest.
//
// `lengths` is the engine's step lengths, a letter to beats (`lengths` from
// /api/vocab, musicgen/notes.py DUR_MAP).

/** Split on commas, except inside [vel+1,prob0.5]. */
const splitTokens = (text) =>
  (text.match(/(?:\[[^\]]*\]|[^,])+/g) || []).map((t) => t.trim()).filter(Boolean);

/** Whether a pattern repeats (`*N`), groups or fits (`[eb,eb,eb]=q`) its tokens, which
 *  the grid can't draw. A `[` inside a token is that drum's own [vel+5,prob0.5]. */
export const writtenOut = (text) => /[*=[]/.test((text || "").replace(/(?<=[^\s,[])\[[^\]]*\]/g, ""));

const endOf = (pattern) => (pattern.length ? pattern.at(-1).at + pattern.at(-1).beats : 0);

/** A pattern's steps, or null if its tokens have a mistake in them. */
export function readPattern(text, lengths) {
  const pattern = [];
  for (const token of splitTokens(text || "")) {
    const beats = lengths[token[0].toLowerCase()];
    const drums = token.slice(1);
    const rest = /^r$/i.test(drums);
    if (!beats || !(rest || /^\s*(?:[a-qs-z](?:\[[^\]]*\])?\s*)+$/i.test(drums))) return null;
    const hits = rest ? [] : [...drums.matchAll(/([a-z])(\[[^\]]*\])?/gi)]
      .map(([, letter, mods = ""]) => ({ letter: letter.toLowerCase(), mods }));
    pattern.push({ at: endOf(pattern), beats, hits });
  }
  return pattern;
}

/** The tokens for `beats` of time that starts with `hits`: one for the hits, as
 *  long as fits, then rests. */
function tokensFor({ beats, hits }, lengths) {
  const tokens = [];
  let left = beats;
  const longestFirst = Object.entries(lengths).sort(([, a], [, b]) => b - a);
  for (const [letter, length] of longestFirst) {
    for (; left >= length; left -= length) {
      const drums = tokens.length ? "" : hits.map((h) => h.letter + h.mods).join("");
      tokens.push(letter + (drums || "r"));
    }
  }
  return tokens;
}

export const writePattern = (pattern, lengths) =>
  pattern.flatMap((step) => tokensFor(step, lengths)).join(", ");

/** Whether every hit, and the end, falls on a step of `beats`. */
export const fitsGrid = (pattern, beats) =>
  [...pattern.map((step) => step.at), endOf(pattern)].every((at) => Number.isInteger(at / beats));

/** The pattern made `beats` long: cut short, or filled up with a rest. */
export function withLength(pattern, beats) {
  const kept = pattern.filter((step) => step.at < beats)
    .map((step) => ({ ...step, beats: Math.min(step.beats, beats - step.at) }));
  const end = endOf(kept);
  return end < beats ? [...kept, { at: end, beats: beats - end, hits: [] }] : kept;
}

/** The pattern with the drum `letter` added at the time `at`, or taken away if
 *  it's there. A longer step that `at` falls in is cut short there. */
export function toggleHit(pattern, letter, at) {
  return pattern.flatMap((step) => {
    if (at < step.at || at >= step.at + step.beats) return [step];
    if (at === step.at) {
      const others = step.hits.filter((h) => h.letter !== letter);
      const hits = others.length < step.hits.length ? others : [...step.hits, { letter, mods: "" }];
      return [{ ...step, hits }];
    }
    return [{ ...step, beats: at - step.at },
      { at, beats: step.at + step.beats - at, hits: [{ letter, mods: "" }] }];
  });
}

export const patternBeats = endOf;
