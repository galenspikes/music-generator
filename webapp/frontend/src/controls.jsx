// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useRef, useState } from "react";
import { AS_TYPED } from "./util.js";

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

// Touch devices: a vertical-drag knob fights page scroll and the target is
// tiny. Render the slider instead — far friendlier under a thumb.
const COARSE =
  typeof window !== "undefined" &&
  window.matchMedia &&
  window.matchMedia("(pointer: coarse)").matches;

function snap(v, step, min) {
  if (!step) return v;
  const n = Math.round((v - min) / step) * step + min;
  // avoid float crud like 0.30000000004
  const decimals = (String(step).split(".")[1] || "").length;
  return Number(n.toFixed(decimals));
}

// Where a value sits on a dial's travel (0 to 1), and back. A ``log`` dial turns by
// ratio, like a synth's time knob: Length is as fine at a few seconds as at many minutes.
const travel = (min, max, log) => (log
  ? { at: (x) => Math.log(x / min) / Math.log(max / min), to: (p) => min * (max / min) ** p }
  : { at: (x) => (x - min) / (max - min || 1), to: (p) => min + p * (max - min) });

// A native range input's settings for a value: a log dial runs over 1000 places along its
// travel. The Slider's input, and the one the keyboard turns on a Knob.
function rangeProps(v, { min, max, step, log, onChange }) {
  const { at, to } = travel(min, max, log);
  return log
    ? { min: 0, max: 1000, step: 1, value: Math.round(at(clamp(v, min, max)) * 1000),
        onChange: (e) => onChange(snap(clamp(to(Number(e.target.value) / 1000), min, max), step, min)) }
    : { min, max, step, value: v, onChange: (e) => onChange(snap(Number(e.target.value), step, min)) };
}

// A value shows as many places as its step, or as many as it has where it is finer, up to
// four: funk's swing of 0.225 reads 0.225 on a knob that turns by 0.01.
const fmt = (v, step) => {
  if (typeof v !== "number") return v;
  let places = (String(step ?? "").split(".")[1] || "").length;
  while (places < 4 && Number(v.toFixed(places)) !== Number(v.toFixed(4))) places++;
  return v.toFixed(places);
};

/* Rotary knob — vertical drag to turn. ~270° sweep. Click value to edit. From the keyboard
   it's a slider named `label`: the arrows turn it as the wheel does, Page Up and Down by a
   tenth, Home and End to its ends, and Enter opens its number. */
export function Knob({ value, min = 0, max = 1, step = 0.01, log = false, label, onChange, format }) {
  const ref = useRef(null);
  const keys = useRef(null);
  const back = useRef(false); // typing began at the keyboard: the keys come back after
  const drag = useRef(null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const v = typeof value === "number" ? value : Number(value) || min;
  const { at, to } = travel(min, max, log);
  const frac = at(clamp(v, min, max));
  const angle = -135 + frac * 270;

  const onDown = (e) => {
    if (editing) return;
    e.preventDefault();
    drag.current = { y: e.clientY ?? e.touches?.[0]?.clientY, frac };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };
  const onMove = (e) => {
    if (!drag.current) return;
    const dy = drag.current.y - e.clientY;
    onChange(snap(clamp(to(clamp(drag.current.frac + dy / 180, 0, 1)), min, max), step, min));
  };
  const onUp = () => {
    drag.current = null;
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
  };
  // A notch of the wheel, or an arrow: a step, or a ninetieth of a log dial's travel.
  const turn = (by) => {
    const next = snap(clamp(log ? to(clamp(frac + by / 90, 0, 1)) : v + by * step, min, max), step, min);
    // A notch always moves it, where a ratio is less than a step.
    onChange(next === v ? snap(clamp(v + by * step, min, max), step, min) : next);
  };
  const wheel = useRef(null);
  wheel.current = (e) => {
    if (editing) return;
    e.preventDefault(); // the knob turns, and the page stays where it is
    turn(e.deltaY < 0 ? 1 : -1);
  };
  const leap = (by) => onChange(snap(clamp(to(clamp(frac + by / 10, 0, 1)), min, max), step, min));
  const KEYS = { ArrowUp: () => turn(1), ArrowRight: () => turn(1), ArrowDown: () => turn(-1),
                 ArrowLeft: () => turn(-1), PageUp: () => leap(1), PageDown: () => leap(-1),
                 Home: () => onChange(min), End: () => onChange(max) };
  const onKey = (e) => {
    if (e.key === "Enter") { back.current = true; startEdit(e); return; }
    if (!KEYS[e.key]) return;
    e.preventDefault();
    KEYS[e.key]();
  };
  useEffect(() => {
    if (!editing && back.current) { back.current = false; keys.current?.focus(); }
  }, [editing]);

  // Not React's onWheel: it listens passively, so the page scrolled too and the console
  // said "Unable to preventDefault inside passive event listener invocation".
  useEffect(() => {
    const knob = ref.current;
    const listen = (e) => wheel.current(e);
    knob.addEventListener("wheel", listen, { passive: false });
    return () => knob.removeEventListener("wheel", listen);
  }, []);

  const startEdit = (e) => {
    e.stopPropagation();
    setEditing(true);
    setDraft(String(v));
  };

  const commitEdit = () => {
    // An unchanged number is left alone: a feel's 0.225 doesn't snap to the step.
    if (draft !== "" && Number(draft) !== v) onChange(snap(clamp(Number(draft), min, max), step, min));
    setEditing(false);
  };

  const shown = format ? format(v) : fmt(v, step);
  const R = 22;
  const a0 = ((-135 - 90) * Math.PI) / 180;
  const a1 = ((angle - 90) * Math.PI) / 180;
  const large = angle - -135 > 180 ? 1 : 0;
  const arc = (a) => `${28 + R * Math.cos(a)} ${28 + R * Math.sin(a)}`;

  return (
    <div className="knob" ref={ref} onPointerDown={onDown} title="drag · scroll">
      <svg viewBox="0 0 56 56" className="knob-svg">
        <circle cx="28" cy="28" r={R} className="knob-track" />
        <path d={`M ${arc(a0)} A ${R} ${R} 0 ${large} 1 ${arc(a1)}`} className="knob-arc" />
        <circle cx="28" cy="28" r="16" className="knob-cap" />
        <line
          x1="28" y1="28"
          x2={28 + 14 * Math.cos((angle - 90) * Math.PI / 180)}
          y2={28 + 14 * Math.sin((angle - 90) * Math.PI / 180)}
          className="knob-needle"
        />
      </svg>
      {editing ? (
        <input
          className="knob-edit"
          type="number"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={commitEdit}
          onKeyDown={(e) => {
            if (e.key === "Enter") commitEdit();
            if (e.key === "Escape") setEditing(false);
          }}
          autoFocus
          min={min}
          max={max}
          step={step}
        />
      ) : (
        <>
          {/* What the keyboard and a screen reader reach: a slider over the dial, unseen. A
              locked cell's fieldset turns it off. */}
          <input ref={keys} className="knob-keys" type="range" aria-label={label} aria-valuetext={shown}
            {...rangeProps(v, { min, max, step, log, onChange })} onKeyDown={onKey} />
          <span className="knob-val" onClick={startEdit} style={{ cursor: "pointer" }}>{shown}</span>
        </>
      )}
    </div>
  );
}

export function Slider({ value, min = 0, max = 100, step = 1, log = false, label, onChange }) {
  const v = typeof value === "number" ? value : Number(value) || min;
  return (
    <div className="slider">
      <input type="range" aria-label={label} {...rangeProps(v, { min, max, step, log, onChange })} />
      <span className="slider-val">{fmt(v, step)}</span>
    </div>
  );
}

export function IntField({ value, min, max, label, onChange }) {
  // Commit on blur / Enter so live regeneration doesn't fire on every digit.
  const [draft, setDraft] = useState(value ?? "");
  useEffect(() => { setDraft(value ?? ""); }, [value]);
  const commit = () => {
    const v = draft === "" ? null : Number(draft);
    if (v !== value) onChange(v);
  };
  return (
    <input
      className="intfield" type="number" value={draft} aria-label={label}
      min={min} max={max}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
    />
  );
}

/** One of a few choices, as hardware buttons. An option is its value, or
 *  { value, label, title } when it shows as something else. */
export function Segmented({ value, options, onChange, label }) {
  return (
    <div className="segmented" role={label ? "group" : undefined} aria-label={label}>
      {options.map((o) => {
        const { value: v, label: shown = v, title } = typeof o === "object" ? o : { value: o };
        return (
          <button
            key={v}
            type="button"
            className={"seg" + (String(value) === String(v) ? " on" : "")}
            title={title}
            onClick={() => onChange(v)}
          >
            {shown}
          </button>
        );
      })}
    </div>
  );
}

/** A choice from a list. An option is its value, or { value, label } when it shows as
 *  something else. */
export function Dropdown({ value, options, label, onChange }) {
  return (
    <select className="dropdown" value={value ?? ""} aria-label={label} onChange={(e) => onChange(e.target.value)}>
      {options.map((o) => {
        const { value: v, label = v } = typeof o === "object" ? o : { value: o };
        return <option key={v} value={v}>{label}</option>;
      })}
    </select>
  );
}

export function Toggle({ value, onChange, label }) {
  const on = value === true || value === 1 || value === "1";
  return (
    <button className={"toggle" + (on ? " on" : "")} onClick={() => onChange(!on)} role="switch" aria-checked={on}
      aria-label={label}>
      <span className="toggle-knob" />
      <span className="toggle-led" />
    </button>
  );
}

export function Chips({ value = [], options, onChange }) {
  const set = new Set((value || []).map(String));
  const flip = (o) => {
    const next = new Set(set);
    next.has(o) ? next.delete(o) : next.add(o);
    onChange([...next]);
  };
  return (
    <div className="chips">
      {options.map((o) => (
        <button key={o} className={"tchip" + (set.has(o) ? " on" : "")} onClick={() => flip(o)}>
          {o}
        </button>
      ))}
    </div>
  );
}

export function TagList({ value = [], onChange, placeholder, label }) {
  const [draft, setDraft] = useState("");
  const list = value || [];
  const add = () => {
    const t = draft.trim();
    if (t) { onChange([...list, t]); setDraft(""); }
  };
  return (
    <div className="taglist">
      <div className="tags">
        {list.map((t, i) => (
          <span key={i} className="tag">
            <code>{t}</code>
            <button onClick={() => onChange(list.filter((_, j) => j !== i))}>×</button>
          </span>
        ))}
      </div>
      <input {...AS_TYPED}
        value={draft} aria-label={label}
        placeholder={placeholder || "add token…"}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && add()}
        onBlur={add}
      />
    </div>
  );
}

/** `whenEmpty` is the value an emptied field stands for. */
export function TextField({ value, onChange, multiline, mono = true, placeholder, label, whenEmpty = "" }) {
  const cls = "textfield" + (mono ? " mono" : "");
  // Local draft, committed on blur (and Enter for single-line) — keeps live
  // regeneration from firing on every keystroke.
  const [draft, setDraft] = useState(value ?? "");
  useEffect(() => { setDraft(value ?? ""); }, [value]);
  const commit = () => {
    const next = draft === "" ? whenEmpty : draft;
    setDraft(next ?? "");
    if ((next ?? "") !== (value ?? "")) onChange(next);
  };
  if (multiline) {
    return (
      <textarea
        className={cls} rows={2} {...AS_TYPED} placeholder={placeholder} aria-label={label}
        value={draft} onChange={(e) => setDraft(e.target.value)} onBlur={commit}
      />
    );
  }
  return (
    <input
      className={cls} {...AS_TYPED} placeholder={placeholder} aria-label={label}
      value={draft} onChange={(e) => setDraft(e.target.value)} onBlur={commit}
      onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
    />
  );
}

/* Dispatch a schema param to the right control. */
export function Control({ param, value, onChange }) {
  const c = param.control;
  const common = { value, onChange, label: param.label }; // what a screen reader calls it
  switch (c) {
    case "knob":
      if (COARSE)
        return <Slider {...common} min={param.min ?? 0} max={param.max ?? 1} step={param.step ?? 0.01} log={param.log} />;
      return <Knob {...common} min={param.min ?? 0} max={param.max ?? 1} step={param.step ?? 0.01} log={param.log} />;
    case "slider":
      return <Slider {...common} min={param.min ?? 0} max={param.max ?? 100} step={param.step ?? 1} />;
    case "int":
      return <IntField {...common} min={param.min} max={param.max} />;
    case "segmented": // its group, the setting's cell, has the name
      return <Segmented value={value} onChange={onChange} options={param.choices || []} />;
    case "dropdown":
      return <Dropdown {...common} options={param.choices || []} />;
    case "toggle":
      return <Toggle {...common} />;
    case "chips":
      return <Chips {...common} options={param.choices || []} />;
    case "taglist":
      return <TagList {...common} />;
    case "text":
    default:
      return <TextField {...common} multiline={param.multiline} whenEmpty={param.default} placeholder={param.empty} />;
  }
}
