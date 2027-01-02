// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useId, useRef, useState } from "react";
import { parsePerc } from "@shared/backend.js";
import { Control, Knob, TagList } from "./controls.jsx";
import { fitsGrid, patternBeats, readPattern, toggleHit, withLength, writePattern, writtenOut } from "./percPattern.js";
import { AS_TYPED } from "./util.js";

// The engine's percussion grammar, on the docs site.
const SYNTAX = "../docs/reference/token-grammar/#2-percussion-tokens-perc-main-perc-interrupters-chord-interrupters";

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
  const [at, setAt] = useState([0, 0]); // the cell Tab comes to: the last one used
  const others = useRef(new Set()); // drums in the pattern that aren't in SEQ_ROWS
  if (writtenOut(value)) {
    // Drawn on the grid, it would come back as plain steps: shown, and left as written.
    return (
      <div className="seq-written">
        <code>{value}</code>
        <div className="seq-note">The grid can't draw repeats, groups or tuplets: this pattern plays as written. Change it in code.</div>
      </div>
    );
  }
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

  // The grid is one stop for Tab; the arrows move inside it, Home and End along a row.
  const [row, step] = [Math.min(at[0], rows.length - 1), Math.min(at[1], steps - 1)];
  const MOVES = { ArrowUp: [row - 1, step], ArrowDown: [row + 1, step], ArrowLeft: [row, step - 1],
                  ArrowRight: [row, step + 1], Home: [row, 0], End: [row, steps - 1] };
  const move = (e) => {
    if (!MOVES[e.key]) return;
    e.preventDefault();
    const [r, i] = MOVES[e.key];
    const to = [Math.max(0, Math.min(r, rows.length - 1)), Math.max(0, Math.min(i, steps - 1))];
    setAt(to);
    e.currentTarget.querySelector(`[data-at="${to[0]} ${to[1]}"]`)?.focus();
  };

  return (
    <div className="seq">
      <div className="seq-bar">
        <span className="seq-lbl">steps</span>
        {[...new Set([...SEQ_SIZES, steps])].sort((a, b) => a - b).map((n) => (
          <button key={n} className={"seq-opt" + (steps === n ? " on" : "")} aria-label={`${n} steps`}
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

      <div className="seq-grid" role="group" aria-label="Drum steps: the arrows move between them" onKeyDown={move}>
        {rows.map((drum, r) => (
          <div className="seq-row" key={drum.letter}>
            <span className="seq-name" title={`${drum.name} (${drum.letter})`}>{drum.name}</span>
            <div className="seq-cells">
              {Array.from({ length: steps }).map((_, i) => {
                const hit = hitAt(drum.letter, i);
                return (
                  <button
                    key={i}
                    className={"seq-cell" + (hit ? " on" : "") + (Number.isInteger(i * beats) ? " beat" : "")}
                    onClick={() => write(toggleHit(full, drum.letter, i * beats))}
                    onFocus={() => setAt([r, i])}
                    tabIndex={r === row && i === step ? 0 : -1}
                    data-at={`${r} ${i}`}
                    aria-label={`${drum.name} step ${i + 1}`}
                    aria-pressed={!!hit}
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
   Drums get a code/grid mode toggle (the step sequencer), starting in `startIn`. `vocab` is the
   engine's: drum names, step lengths, and the library grooves whose `part`
   ("main" or "interrupters") the field suggests. */
export function PercField({ value, onChange, kind = "drums", placeholder, vocab, part = "main", startIn = "code" }) {
  const [parsed, setParsed] = useState({ ok: true, tokens: [] });
  const [mode, setMode] = useState(startIn);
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
          {...AS_TYPED}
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
      {/* what each token plays, while typing them: the grid shows it itself */}
      {parsed.tokens.length > 0 && !(mode === "grid" && kind === "drums") && (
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

/* ---- Pattern: one control for the three ways to choose the drums ---- */
// Stages win over a library groove, which wins over the pattern (the engine's order:
// musicgen/arrangement.py). The one lit plays. Choosing one turns the stronger ones off,
// as a song section does; they come back if chosen again while the Editor is open.
const SOURCES = [["pattern", "pattern"], ["library", "library groove"], ["stages", "stages"]];
export const patternSource = (spec) =>
  ((spec.perc_stages || []).length ? "stages" : spec.perc_main_key ? "library" : "pattern");

export function PatternControl({ spec, setField, vocab }) {
  const kept = useRef({});
  const source = patternSource(spec);
  const choose = (next) => {
    if (next === source) return;
    const stronger = { pattern: ["perc_main_key", "perc_stages"], library: ["perc_stages"], stages: [] }[next];
    for (const name of stronger) {
      if ((spec[name] || []).length) kept.current[name] = spec[name];
      setField(name)(null);
    }
    if (next === "library") setField("perc_main_key")(kept.current.perc_main_key || vocab.grooves?.[0]?.name);
    // A first stage is the pattern you have, for sixteen beats.
    if (next === "stages") setField("perc_stages")(kept.current.perc_stages || [`16:${spec.perc_main || "qb, eg, qc, eg"}`]);
  };
  return (
    <div className="pattern">
      <div className="segmented sources" role="group" aria-label="where the drums come from">
        {SOURCES.map(([key, label]) => (
          <button key={key} type="button" className={"seg" + (key === source ? " on" : "")}
            aria-pressed={key === source} onClick={() => choose(key)}>
            <i className="lamp" />{label}
          </button>
        ))}
      </div>
      {source === "pattern" && (
        <PercField value={spec.perc_main || ""} kind="drums" vocab={vocab} startIn="grid"
          onChange={setField("perc_main")} />
      )}
      {source === "library" && (
        <select className="dropdown" value={spec.perc_main_key || ""} aria-label="library groove"
          onChange={(e) => setField("perc_main_key")(e.target.value)}>
          {(vocab.grooves || []).map((g) => (
            <option key={g.name} value={g.name}>{g.name}{bpmLabel(g.bpm)}</option>
          ))}
        </select>
      )}
      {source === "stages" && (
        <TagList value={spec.perc_stages || []} onChange={setField("perc_stages")}
          placeholder="beats:pattern|fill, then Enter (@name for a library groove)" />
      )}
    </div>
  );
}

/* ---- Fills: your own motifs, and fills from library grooves, in one list ---- */
export function FillsControl({ spec, setField, vocab }) {
  const fromGrooves = spec.perc_intr_keys || [];
  const offered = (vocab.grooves || []).filter((g) => (g.interrupters || []).length && !fromGrooves.includes(g.name));
  const setGrooves = setField("perc_intr_keys");
  return (
    <div className="fills">
      <PercList value={spec.perc_interrupters || []} kind="drums" vocab={vocab}
        onChange={(v) => setField("perc_interrupters")(v)} />
      {fromGrooves.length > 0 && (
        <div className="tags">
          {fromGrooves.map((name) => (
            <span key={name} className="tag from-groove">
              <code>fills from {name}</code>
              <button type="button" aria-label={`remove fills from ${name}`}
                onClick={() => setGrooves(fromGrooves.filter((g) => g !== name))}>×</button>
            </span>
          ))}
        </div>
      )}
      <select className="dropdown add-fills" value="" aria-label="add fills from a groove"
        onChange={(e) => e.target.value && setGrooves([...fromGrooves, e.target.value])}>
        <option value="">+ fills from a groove…</option>
        {offered.map((g) => <option key={g.name} value={g.name}>{g.name}</option>)}
      </select>
    </div>
  );
}

/* ---- Fill rate: one dial, or a ramp from a start to an end ("0.1:0.6", a path) ---- */
const parseRamp = (text) => {
  if (typeof text !== "string" || !text.includes(":")) return null;
  const parts = text.split(":").map(Number);
  return parts.length === 2 && parts.every((n) => !Number.isNaN(n)) ? parts : null;
};
const short = (n) => String(Math.round(n * 100) / 100);
export function FillRate({ param, value, onChange }) {
  const ramp = parseRamp(value);
  const rate = ramp ? ramp[0] : Number(value) || 0;
  const put = (i) => (v) => {
    const next = [...(ramp || [rate, rate])];
    next[i] = v;
    onChange(next.map(short).join(":"));
  };
  return (
    <div className="fill-rate">
      {!ramp && <Control param={param} value={rate} onChange={onChange} />}
      <div className={"ramp" + (ramp ? "" : " unset")} title="A ramp: the fill rate from the start to the end">
        {["start", "end"].map((end, i) => (
          <div className="ramp-dial" key={end} data-end={end}>
            <Knob value={ramp ? ramp[i] : rate} min={0} max={1} step={0.05} onChange={put(i)}
              label={`${param.label} at the ${end}`} />
            <small>{end}</small>
          </div>
        ))}
        {ramp && <button type="button" className="ramp-off" title="no ramp: one fill rate"
          onClick={() => onChange(ramp[0])}>×</button>}
      </div>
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
