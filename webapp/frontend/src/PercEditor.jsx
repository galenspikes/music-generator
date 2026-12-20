// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useId, useRef, useState } from "react";
import {
  fitsGrid, patternBeats, readPattern, stepBeats, toggleHit, withLength, writePattern,
} from "./percPattern.js";

// A few ready-to-tweak drum patterns offered as autocomplete on the code
// field (plan 4.1). Kept short and idiomatic — a starting point, not a preset
// library. Letters match the actual drum map (b=kick, c=snare, g=hi-hat, …).
const COMMON_DRUM_PATTERNS = [
  "qb, eg, qc, eg",          // four-on-the-floor backbeat
  "qb, qc, qb, qc",          // plain kick/snare
  "sb, sg, sc, sg",          // sixteenth groove
  "eb, eg, ec, eg, eb, eg, ec, eg", // busy eighths
  "qb, er, sc, sc",          // syncopated
];
const COMMON_CHORD_PATTERNS = ["ec, er, sc, qr", "qc, qc, qc, qc", "hc, hr"];

// letter → friendly label from the drum map (values may be a bare string or a
// {label, note} object, depending on how vocab is served).
const drumLabel = (v) => (v && typeof v === "object" ? v.label : v) || "";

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
const SEQ_ROWS = [
  { letter: "b", name: "Kick" },
  { letter: "c", name: "Snare" },
  { letter: "g", name: "Hat" },
  { letter: "i", name: "Open Hat" },
  { letter: "f", name: "Clap" },
  { letter: "k", name: "Ride" },
  { letter: "s", name: "Tom" },
  { letter: "x", name: "Cowbell" },
];
const SEQ_SIZES = [8, 16, 32];
const SEQ_LENGTHS = [["e", "8th"], ["s", "16th"], ["t", "32nd"]];

function PercSequencer({ value, onChange, drums }) {
  const [chosen, setChosen] = useState("s");
  const others = useRef(new Set()); // drums in the pattern that aren't in SEQ_ROWS
  const pattern = readPattern(value);
  if (!pattern) {
    return <div className="seq-note">⚠ there's a mistake in this pattern — fix it in code</div>;
  }

  // The grid is as long as the pattern, and as fine as it needs.
  const fits = (length) => fitsGrid(pattern, stepBeats(length));
  const length = [chosen, "s", "t"].find(fits);
  const beats = stepBeats(length);
  const steps = patternBeats(pattern) / beats || 16;
  const full = withLength(pattern, steps * beats); // an empty one is a rest

  const write = (p) => onChange(writePattern(p));
  const hitAt = (letter, i) =>
    full.find((step) => step.at === i * beats)?.hits.find((h) => h.letter === letter);

  pattern.flatMap((step) => step.hits).forEach(({ letter }) => {
    if (!SEQ_ROWS.some((r) => r.letter === letter)) others.current.add(letter);
  });
  const rows = [...SEQ_ROWS, ...[...others.current].sort().map(
    (letter) => ({ letter, name: drumLabel(drums?.[letter]) || letter }))];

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
   Drums get a code/grid mode toggle (the step sequencer). */
export function PercField({ value, onChange, kind = "drums", placeholder, drums }) {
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
      fetch("/api/parse-perc", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ pattern: draft, kind }),
      })
        .then((r) => r.json())
        .then(setParsed)
        .catch(() => {});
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
          <a className="tok-help" href="https://github.com/galenspikes/music-generator/blob/main/docs/reference/token-grammar.md#percussion"
            target="_blank" rel="noreferrer" title="Percussion token syntax reference">syntax ↗</a>
        </div>
      )}

      {kind === "drums" && showLegend && <DrumLegend drums={drums} />}

      {mode === "grid" && kind === "drums" ? (
        <PercSequencer value={value} onChange={onChange} drums={drums} />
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
          {(kind === "chord" ? COMMON_CHORD_PATTERNS : COMMON_DRUM_PATTERNS).map((p) => (
            <option value={p} key={p} />
          ))}
        </datalist>
        <div className="tok-hint">
          {kind === "chord"
            ? <>Tokens like <code>ec, er, sc</code> (duration + c/r).</>
            : <>Tokens like <code>qb, eg, qc</code> (duration + drum letter) — or use <b>grid</b>.</>}
          {kind === "chord" && (
            <> <a className="tok-help" href="https://github.com/galenspikes/music-generator/blob/main/docs/reference/token-grammar.md#percussion"
              target="_blank" rel="noreferrer">syntax ↗</a></>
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
export function PercList({ value = [], onChange, kind = "drums", drums }) {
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
            <PercField value={motif} kind={kind} drums={drums} onChange={(v) => update(i, v)} />
          </div>
          <button className="cx" onClick={() => remove(i)}>×</button>
        </div>
      ))}
      <button className="cadd" onClick={add}>+ motif</button>
    </div>
  );
}
