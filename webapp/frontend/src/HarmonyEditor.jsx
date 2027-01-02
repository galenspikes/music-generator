// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useMemo, useRef, useState } from "react";

import { fetchRecipes, parseKeys } from "@shared/backend.js";
import { blocksToKeys, parseToken, splitTopLevel } from "@shared/chordTokens.js";
import ChordCards from "./chords/ChordCards.jsx";
import { AS_TYPED } from "./util.js";

const notesTitle = (c) =>
  c.notes && c.notes.length ? `${c.label}: ${c.notes.join(" ")}` : `${c.label} (quality from families)`;

/** The chord chart, as text ("code") or as cards to tap ("build"). `strike(keys,
 *  count)` plays a card as the patch would; `strikeError` says why it didn't.
 *  It opens on the cards when `buildFirst()` says so. `empty` is what an empty chart
 *  plays (the schema's), shown greyed in the text box. */
export default function HarmonyEditor({ value, onChange, label, empty, strike, strikeError, buildFirst }) {
  const [mode, setMode] = useState(() => (buildFirst?.() ? "build" : "code"));
  const [recipes, setRecipes] = useState([]);
  // The engine's reading of `keys`, the text it read.
  const [parsed, setParsed] = useState({ ok: true, chords: [], keys: "" });
  const debounce = useRef(null);

  // Draft drives the textarea + chip strip live; the committed `keys` (and
  // thus audio regeneration) only updates on blur, so typing a chord doesn't
  // regenerate on every keystroke.
  const [draft, setDraft] = useState(value || "");
  useEffect(() => { setDraft(value || ""); }, [value]);
  const commitKeys = () => { if (draft !== (value || "")) onChange(draft); };

  useEffect(() => {
    fetchRecipes().then(setRecipes).catch(() => {});
  }, []);

  // Live parse for the chip strip + inline error (on the uncommitted draft).
  useEffect(() => {
    clearTimeout(debounce.current);
    debounce.current = setTimeout(() => {
      parseKeys(draft).then((r) => setParsed({ ...r, keys: draft })).catch(() => {});
    }, 250);
    return () => clearTimeout(debounce.current);
  }, [draft]);

  const blocks = useMemo(() => splitTopLevel(value || "").map(parseToken), [value]);
  const setBlocks = (next) => onChange(blocksToKeys(next));

  const segments = parsed.segments || [];
  const rows = Math.min(16, Math.max(3, (draft || "").split("\n").length + 1));

  return (
    <div className="harm">
      <div className="harm-modes">
        <button className={"hm" + (mode === "code" ? " on" : "")} onClick={() => setMode("code")} title="Edit chord tokens directly">code</button>
        <button className={"hm" + (mode === "build" ? " on" : "")} onClick={() => { commitKeys(); setMode("build"); }} title="Build chords by tapping cards">build</button>
        <a className="tok-help" href="../docs/reference/token-grammar/#1-chord-tokens-keys"
          target="_blank" rel="noreferrer" title="Chord token syntax reference">syntax ↗</a>
      </div>

      {mode === "code" ? (
        <>
        <textarea
          className={"harm-text" + (parsed.ok ? "" : " err")}
          rows={rows} {...AS_TYPED} aria-label={label}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={commitKeys}
          placeholder={empty && `${empty}\n\nEmpty, it holds home's chord.`}
        />
        <div className="tok-hint">Tokens like <code>C::maj7</code> or <code>[A, G]*16</code> — or switch to <b>build</b>, or copy from a demo.</div>
        </>
      ) : (
        <ChordCards blocks={blocks} setBlocks={setBlocks} recipes={recipes} strike={strike}
          parsed={parsed.keys === (value || "") ? parsed : null} />
      )}

      {mode === "build" && strikeError && <div className="harm-err" role="alert">⚠ {strikeError}</div>}
      {!parsed.ok && (
        <div className="harm-err">⚠ {parsed.error}</div>
      )}

      {parsed.ok && segments.length > 0 && (
        <div className="harm-strip">
          <div className="strip-head">
            <span className="strip-label">plays</span>
            <span className="strip-count">{parsed.total} chord{parsed.total === 1 ? "" : "s"}</span>
          </div>
          <div className="strip-chips">
            {segments.map((s, i) =>
              s.type === "group" ? (
                <span className="cchip group" key={i}
                  title={s.chords.map(notesTitle).join("  ·  ")}>
                  <span className="grp-b">[</span>
                  {s.chords.map((c, j) => <span className="grp-ch" key={j}>{c.label}</span>)}
                  <span className="grp-b">]</span>
                  <b>×{s.reps}</b>
                </span>
              ) : (
                <span className="cchip" key={i} title={notesTitle(s)}>
                  {s.label}{s.reps > 1 && <b>×{s.reps}</b>}
                </span>
              )
            )}
          </div>
        </div>
      )}
    </div>
  );
}
