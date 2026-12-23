// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useId, useRef, useState } from "react";
import { parsePerc } from "@shared/backend.js";
import { fitsGrid, patternBeats, readPattern, toggleHit, withLength, writePattern } from "./percPattern.js";

// The engine's percussion grammar, on the docs site.
const SYNTAX = "https://galenspikes.github.io/music-generator/docs/reference/token-grammar/#2-percussion-tokens-perc-main-perc-interrupters-chord-interrupters";

// Rhythms for a chord interrupter (c = the chord, r = a rest). The percussion
// library has drum grooves only.
const CHORD_RHYTHMS = ["ec, er, sc, qr", "qc, qc, qc, qc", "hc, hr"];

/** The drum field's suggestions: the percussion library's patterns, `part`
 *  being "main" or "interrupters", each labelled with its groove. */
const libraryPatterns = (grooves, part) => {
  const seen = new Map();
  for (const g of grooves || []) for (const p of g[part] || []) if (!seen.has(p)) seen.set(p, g.name);
  return [...seen].map(([value, label]) => ({ value, label }));
};

// A drum letter's name in the engine's drum map: {note, label}.
const drumLabel = (v) => v?.label || "";

// A collapsible "what does each letter mean" crib, driven by the live drum map
// (never a hard-coded guess). Toggled by the ? button next to the field.
function DrumLegend({ drums }) {
  const entries = Object.entries(drums || {});
  if (entries.length === 0) {
    return <div className="perc-legend-empty">Drum letters unavailable.</div>;
  }
  return (
    <div className="perc-legend" role="group" aria-label="drum letter legend">
      {entries.map(([letter, v]) => (
        <span className="perc-legend-item" key={letter}>
          <code>{letter}</code> {drumLabel(v)}
        </span>
      ))}
    </div>
  );
}

/* ---- the step grid ---- */
// The drums that always have a row (kick, snare, closed and open hat, clap,
// ride, low tom, cowbell); any other drum in the pattern gets one too. Their
// names come from the drum map.
const SEQ_ROWS = ["b", "c", "g", "i", "f", "k", "s", "x"];
const SEQ_SIZES = [8, 16, 32];
const SEQ_LENGTHS = [["e", "8th"], ["s", "16th"], ["t", "32nd"]];

function PercSequencer({ value, onChange, drums, lengths }) {
  const [chosen, setChosen] = useState("s");
  const others = useRef(new Set()); // drums in the pattern that aren't in SEQ_ROWS
  const pattern = readPattern(value, lengths);
  if (!pattern) {
    return <div className="seq-note">⚠ there's a mistake in this pattern — fix it in code</div>;
  }

  // The grid is as long as the pattern, and as fine as it needs.
  const fits = (length) => fitsGrid(pattern, lengths[length]);
  const length = [chosen, "s", "t"].find(fits);
  const beats = lengths[length];
  const steps = patternBeats(pattern) / beats || 16;
  const full = withLength(pattern, steps * beats); // an empty one is a rest

  const write = (p) => onChange(writePattern(p, lengths));
  const hitAt = (letter, i) =>
    full.find((step) => step.at === i * beats)?.hits.find((h) => h.letter === letter);

  pattern.flatMap((step) => step.hits).forEach(({ letter }) => {
    if (!SEQ_ROWS.includes(letter)) others.current.add(letter);
  });
  const rows = [...SEQ_ROWS, ...[...others.current].sort()].map(
    (letter) => ({ letter, name: drumLabel(drums?.[letter]) || letter }));

  return (
    <div className="seq">
      <div className="seq-bar">
        <span className="seq-lbl">steps</span>
        {[...new Set([...SEQ_SIZES, steps])].sort((a, b) => a - b).map((n) => (
          <button key={n} className={"seq-opt" + (steps === n ? " on" : "")}
            onClick={() => write(withLength(pattern, n * beats))}>{n}</button>
        ))}
        <span className="seq-lbl">grid</span>
        {SEQ_LENGTHS.map(([l, lbl]) => (
          <button key={l} className={"seq-opt" + (length === l ? " on" : "")} disabled={!fits(l)}
            title={fits(l) ? undefined : "this pattern has hits in between"}
            onClick={() => setChosen(l)}>{lbl}</button>
        ))}
        <button className="seq-clear" onClick={() => write(withLength([], steps * beats))}>clear</button>
      </div>

      <div className="seq-grid">
        {rows.map((row) => (
          <div className="seq-row" key={row.letter}>
            <span className="seq-name" title={`${row.name} (${row.letter})`}>{row.name}</span>
            <div className="seq-cells">
              {Array.from({ length: steps }).map((_, i) => {
                const hit = hitAt(row.letter, i);
                return (
                  <button
                    key={i}
                    className={"seq-cell" + (hit ? " on" : "") + (Number.isInteger(i * beats) ? " beat" : "")}
                    onClick={() => write(toggleHit(full, row.letter, i * beats))}
                    aria-label={`${row.name} step ${i + 1}`}
                    title={hit?.mods || undefined}
                  />
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* A single percussion / interrupter motif. kind = "drums" | "chord".
   Drums get a code/grid mode toggle (the step sequencer). `vocab` is the
   engine's: drum names, step lengths, and the library grooves whose `part`
   ("main" or "interrupters") the field suggests. */
export function PercField({ value, onChange, kind = "drums", placeholder, vocab, part = "main" }) {
  const [parsed, setParsed] = useState({ ok: true, tokens: [] });
  const [mode, setMode] = useState("code");
  const [showLegend, setShowLegend] = useState(false);
  const debounce = useRef(null);
  const listId = useId(); // unique per field so multiple motifs don't collide

  // Draft drives the field + chip strip live; audio regeneration only fires
  // when the committed value changes on blur (not on every keystroke).
  const [draft, setDraft] = useState(value || "");
  useEffect(() => { setDraft(value || ""); }, [value]);
  const commit = () => { if (draft !== (value || "")) onChange(draft); };

  useEffect(() => {
    clearTimeout(debounce.current);
    if (!draft || !draft.trim()) { setParsed({ ok: true, tokens: [] }); return; }
    debounce.current = setTimeout(() => {
      parsePerc(draft, kind)
        .then(setParsed)
        .catch((err) => setParsed({ ok: false, error: `Couldn't read it: ${err.message}`, tokens: [] }));
    }, 220);
    return () => clearTimeout(debounce.current);
  }, [draft, kind]);

  return (
    <div className="perc">
      {kind === "drums" && (
        <div className="perc-modes">
          <button className={"hm" + (mode === "code" ? " on" : "")} onClick={() => setMode("code")} title="Edit drum pattern with tokens">code</button>
          <button className={"hm" + (mode === "grid" ? " on" : "")} onClick={() => { commit(); setMode("grid"); }} title="Visually edit with step sequencer">grid</button>
          <button className={"hm perc-legend-btn" + (showLegend ? " on" : "")}
            aria-expanded={showLegend} title="Show what each drum letter means"
            onClick={() => setShowLegend((s) => !s)}>? letters</button>
          <a className="tok-help" href={SYNTAX}
            target="_blank" rel="noreferrer" title="Percussion token syntax reference">syntax ↗</a>
        </div>
      )}

      {kind === "drums" && showLegend && <DrumLegend drums={vocab.drums} />}

      {mode === "grid" && kind === "drums" ? (
        <PercSequencer value={value} onChange={onChange} drums={vocab.drums} lengths={vocab.lengths} />
      ) : (
        <>
        <input
          className={"perc-text" + (parsed.ok ? "" : " err")}
          spellCheck={false}
          list={listId}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={commit}
          onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
          placeholder={placeholder || (kind === "chord" ? "ec, er, sc, qr" : "qb, eg, qc, eg")}
        />
        <datalist id={listId}>
          {kind === "chord"
            ? CHORD_RHYTHMS.map((p) => <option value={p} key={p} />)
            : libraryPatterns(vocab.grooves, part).map((p) => <option value={p.value} label={p.label} key={p.value} />)}
        </datalist>
        <div className="tok-hint">
          {kind === "chord"
            ? <>Tokens like <code>ec, er, sc</code> (duration + c/r).</>
            : <>Tokens like <code>qb, eg, qc</code> (duration + drum letter) — or use <b>grid</b>.</>}
          {kind === "chord" && (
            <> <a className="tok-help" href={SYNTAX} target="_blank" rel="noreferrer">syntax ↗</a></>
          )}
        </div>
        </>
      )}

      {!parsed.ok && parsed.error && <div className="perc-err">⚠ {parsed.error}</div>}
      {parsed.tokens.length > 0 && (
        <div className="perc-strip">
          {parsed.tokens.map((t, i) =>
            t.ok ? (
              <span className={"pchip" + (t.rest ? " rest" : "")} key={i}>
                <b className="dur">{t.dur}</b>
                {t.rest ? "rest" : t.hits.join(" + ")}
              </span>
            ) : (
              <span className="pchip bad" key={i} title={t.error}>{t.token} ✕</span>
            )
          )}
        </div>
      )}
    </div>
  );
}

const bpmLabel = (b) => (Array.isArray(b) && b.length === 2 ? ` · ${b[0]}–${b[1]} bpm` : "");

/* Pick a preset groove by name (perc_main_key). */
export function GrooveSelect({ value, grooves = [], onChange }) {
  return (
    <select className="dropdown" value={value || ""}
      onChange={(e) => onChange(e.target.value || null)}>
      <option value="">(none — use perc main)</option>
      {grooves.map((g) => (
        <option key={g.name} value={g.name}>{g.name}{bpmLabel(g.bpm)}</option>
      ))}
    </select>
  );
}

/* Multi-select preset grooves to borrow fills from (perc_intr_keys). */
export function GrooveMulti({ value = [], grooves = [], onChange }) {
  const set = new Set(value || []);
  const flip = (n) => {
    const s = new Set(set);
    s.has(n) ? s.delete(n) : s.add(n);
    onChange([...s]);
  };
  return (
    <div className="chips">
      {grooves.map((g) => (
        <button key={g.name} className={"tchip" + (set.has(g.name) ? " on" : "")}
          title={`fills from ${g.name}`} onClick={() => flip(g.name)}>
          {g.name}
        </button>
      ))}
    </div>
  );
}

/* A list of motifs (perc_interrupters / chord_interrupters). */
export function PercList({ value = [], onChange, kind = "drums", vocab }) {
  const list = value || [];
  const update = (i, v) => onChange(list.map((x, j) => (j === i ? v : x)));
  const remove = (i) => onChange(list.filter((_, j) => j !== i));
  const add = () => onChange([...list, ""]);
  return (
    <div className="perclist">
      {list.map((motif, i) => (
        <div className="perc-row" key={i}>
          <span className="perc-idx">{i + 1}</span>
          <div className="perc-row-body">
            <PercField value={motif} kind={kind} vocab={vocab} part="interrupters" onChange={(v) => update(i, v)} />
          </div>
          <button className="cx" onClick={() => remove(i)}>×</button>
        </div>
      ))}
      <button className="cadd" onClick={add}>+ motif</button>
    </div>
  );
}
