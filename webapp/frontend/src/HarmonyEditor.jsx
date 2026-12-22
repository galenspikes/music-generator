// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useRef, useState } from "react";

import { fetchVocab, parseKeys } from "@shared/backend.js";
import { BARE, ROOTS, blocksToKeys, parseToken, splitTopLevel } from "@shared/chordTokens.js";

// Build mode edits chords one at a time; a [ ]*N group stays as its text.
const toBlock = (text) => {
  const b = parseToken(text);
  return b.kind === "group" ? { kind: "raw", text: b.text, id: b.id } : b;
};

const notesTitle = (c) =>
  c.notes && c.notes.length ? `${c.label}: ${c.notes.join(" ")}` : `${c.label} (quality from families)`;

export default function HarmonyEditor({ value, onChange }) {
  const [mode, setMode] = useState("code");
  const [recipes, setRecipes] = useState([]);
  const [parsed, setParsed] = useState({ ok: true, chords: [] });
  const debounce = useRef(null);

  // Draft drives the textarea + chip strip live; the committed `keys` (and
  // thus audio regeneration) only updates on blur, so typing a chord doesn't
  // regenerate on every keystroke.
  const [draft, setDraft] = useState(value || "");
  useEffect(() => { setDraft(value || ""); }, [value]);
  const commitKeys = () => { if (draft !== (value || "")) onChange(draft); };

  useEffect(() => {
    fetchVocab().then((d) => setRecipes(d.recipes || [])).catch(() => {});
  }, []);

  // Live parse for the chip strip + inline error (on the uncommitted draft).
  useEffect(() => {
    clearTimeout(debounce.current);
    debounce.current = setTimeout(() => {
      parseKeys(draft).then(setParsed).catch(() => {});
    }, 250);
    return () => clearTimeout(debounce.current);
  }, [draft]);

  const blocks = mode === "build" ? splitTopLevel(value || "").map(toBlock) : [];
  const setBlocks = (next) => onChange(blocksToKeys(next));
  const editBlock = (i, patch) =>
    setBlocks(blocks.map((b, j) => (j === i ? { ...b, ...patch } : b)));
  const addBlock = () =>
    setBlocks([...blocks, { kind: "chord", root: "C", recipe: "maj7", inv: "", bass: "", rep: 1 }]);

  const segments = parsed.segments || [];
  const rows = Math.min(16, Math.max(3, (draft || "").split("\n").length + 1));

  return (
    <div className="harm">
      <div className="harm-modes">
        <button className={"hm" + (mode === "code" ? " on" : "")} onClick={() => setMode("code")} title="Edit chord tokens directly">code</button>
        <button className={"hm" + (mode === "build" ? " on" : "")} onClick={() => { commitKeys(); setMode("build"); }} title="Visually build chords with dropdowns">build</button>
        <a className="tok-help" href="https://github.com/galenspikes/music-generator/blob/main/docs/reference/token-grammar.md"
          target="_blank" rel="noreferrer" title="Chord token syntax reference">syntax ↗</a>
      </div>

      {mode === "code" ? (
        <>
        <textarea
          className={"harm-text" + (parsed.ok ? "" : " err")}
          rows={rows} spellCheck={false}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={commitKeys}
          placeholder={"C::maj7, A::min9, D::min7, G::13\n\nrepeat sections with groups:\n[A, G]*16,  C::maj7, F::maj9, ..."}
        />
        <div className="tok-hint">Tokens like <code>C::maj7</code> or <code>[A, G]*16</code> — or switch to <b>build</b>, or copy from a demo.</div>
        </>
      ) : (
        <div className="harm-build">
          {blocks.map((b, i) =>
            b.kind === "raw" ? (
              <div className="cblock raw" key={i}>
                <input value={b.text} spellCheck={false}
                  onChange={(e) => editBlock(i, { text: e.target.value })} />
                <button className="cx" onClick={() => setBlocks(blocks.filter((_, j) => j !== i))}>×</button>
              </div>
            ) : (
              <div className="cblock" key={i}>
                <select value={b.root} onChange={(e) => editBlock(i, { root: e.target.value })}>
                  {ROOTS.map((r) => <option key={r}>{r}</option>)}
                </select>
                <select className="rec" value={b.recipe} onChange={(e) =>
                  editBlock(i, e.target.value === BARE ? { recipe: BARE, inv: "", bass: "" } : { recipe: e.target.value })}>
                  <option value={BARE}>{BARE}</option>
                  {recipes.map((r) => <option key={r}>{r}</option>)}
                </select>
                <input className="inv" placeholder="inv" value={b.inv}
                  onChange={(e) => editBlock(i, { inv: e.target.value.replace(/[^0-9]/g, "") })} />
                <select className="bass" value={b.bass} onChange={(e) => editBlock(i, { bass: e.target.value })}>
                  <option value="">/bass</option>
                  {ROOTS.map((r) => <option key={r}>{r}</option>)}
                </select>
                <label className="rep-wrap" title="Repeat this chord N times (1–64)">
                  <span className="rep-x">×</span>
                  <RepInput value={b.rep} onCommit={(n) => editBlock(i, { rep: n })} />
                </label>
                <button className="cx" title="remove chord" onClick={() => setBlocks(blocks.filter((_, j) => j !== i))}>×</button>
              </div>
            )
          )}
          <button className="cadd" onClick={addBlock}>+ chord</button>
          <div className="harm-hint">
            <b>×N</b> repeats a chord in place (1–64). For grouped repeats like{" "}
            <code>[A, G]*16</code>, use <b>code</b> mode.
          </div>
        </div>
      )}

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

// Repeat-count field. The old <input type="number"> re-clamped to 1 on every
// keystroke, so the value could never be cleared and retyped. This keeps a
// local editable string (digits only), and validates/clamps to 1–64 only when
// you leave the field (blur or Enter).
function RepInput({ value, onCommit }) {
  const [text, setText] = useState(String(value));
  useEffect(() => { setText(String(value)); }, [value]);
  const commit = () => {
    const n = parseInt(text, 10);
    const clamped = Number.isFinite(n) ? Math.min(64, Math.max(1, n)) : 1;
    setText(String(clamped));
    if (clamped !== value) onCommit(clamped);
  };
  return (
    <input
      className="rep" type="text" inputMode="numeric" aria-label="repeat count"
      value={text}
      onChange={(e) => setText(e.target.value.replace(/[^0-9]/g, "").slice(0, 2))}
      onBlur={commit}
      onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); e.currentTarget.blur(); } }}
    />
  );
}
