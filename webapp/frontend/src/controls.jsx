// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useRef, useState } from "react";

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

const fmt = (v, step) => {
  const decimals = (String(step ?? "").split(".")[1] || "").length;
  return typeof v === "number" ? v.toFixed(decimals) : v;
};

/* Rotary knob — vertical drag to turn. ~270° sweep. Click value to edit. */
export function Knob({ value, min = 0, max = 1, step = 0.01, onChange, format }) {
  const ref = useRef(null);
  const drag = useRef(null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const v = typeof value === "number" ? value : Number(value) || min;
  const frac = (clamp(v, min, max) - min) / (max - min || 1);
  const angle = -135 + frac * 270;

  const onDown = (e) => {
    if (editing) return;
    e.preventDefault();
    drag.current = { y: e.clientY ?? e.touches?.[0]?.clientY, v };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };
  const onMove = (e) => {
    if (!drag.current) return;
    const dy = drag.current.y - e.clientY;
    const next = snap(clamp(drag.current.v + (dy / 180) * (max - min), min, max), step, min);
    onChange(next);
  };
  const onUp = () => {
    drag.current = null;
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
  };
  const onWheel = (e) => {
    if (editing) return;
    e.preventDefault();
    onChange(snap(clamp(v + (e.deltaY < 0 ? step : -step), min, max), step, min));
  };

  const startEdit = (e) => {
    e.stopPropagation();
    setEditing(true);
    setDraft(String(v));
  };

  const commitEdit = () => {
    if (draft !== "") onChange(snap(clamp(Number(draft), min, max), step, min));
    setEditing(false);
  };

  const R = 22;
  const a0 = ((-135 - 90) * Math.PI) / 180;
  const a1 = ((angle - 90) * Math.PI) / 180;
  const large = angle - -135 > 180 ? 1 : 0;
  const arc = (a) => `${28 + R * Math.cos(a)} ${28 + R * Math.sin(a)}`;

  return (
    <div className="knob" ref={ref} onPointerDown={onDown} onWheel={onWheel} title="drag · scroll">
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
        <span className="knob-val" onClick={startEdit} style={{ cursor: "pointer" }}>
          {format ? format(v) : fmt(v, step)}
        </span>
      )}
    </div>
  );
}

export function Slider({ value, min = 0, max = 100, step = 1, onChange }) {
  const v = typeof value === "number" ? value : Number(value) || min;
  return (
    <div className="slider">
      <input
        type="range" min={min} max={max} step={step} value={v}
        onChange={(e) => onChange(snap(Number(e.target.value), step, min))}
      />
      <span className="slider-val">{fmt(v, step)}</span>
    </div>
  );
}

export function IntField({ value, min, max, onChange }) {
  // Commit on blur / Enter so live regeneration doesn't fire on every digit.
  const [draft, setDraft] = useState(value ?? "");
  useEffect(() => { setDraft(value ?? ""); }, [value]);
  const commit = () => {
    const v = draft === "" ? null : Number(draft);
    if (v !== value) onChange(v);
  };
  return (
    <input
      className="intfield" type="number" value={draft}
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
export function Dropdown({ value, options, onChange }) {
  return (
    <select className="dropdown" value={value ?? ""} onChange={(e) => onChange(e.target.value)}>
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

export function TagList({ value = [], onChange, placeholder }) {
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
      <input
        value={draft}
        placeholder={placeholder || "add token…"}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && add()}
        onBlur={add}
      />
    </div>
  );
}

/** `whenEmpty` is the value an emptied field stands for. */
export function TextField({ value, onChange, multiline, mono = true, placeholder, whenEmpty = "" }) {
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
        className={cls} rows={2} spellCheck={false} placeholder={placeholder}
        value={draft} onChange={(e) => setDraft(e.target.value)} onBlur={commit}
      />
    );
  }
  return (
    <input
      className={cls} spellCheck={false} placeholder={placeholder}
      value={draft} onChange={(e) => setDraft(e.target.value)} onBlur={commit}
      onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
    />
  );
}

/* Dispatch a schema param to the right control. */
export function Control({ param, value, onChange }) {
  const c = param.control;
  const common = { value, onChange };
  switch (c) {
    case "knob":
      if (COARSE)
        return <Slider {...common} min={param.min ?? 0} max={param.max ?? 1} step={param.step ?? 0.01} />;
      return <Knob {...common} min={param.min ?? 0} max={param.max ?? 1} step={param.step ?? 0.01} />;
    case "slider":
      return <Slider {...common} min={param.min ?? 0} max={param.max ?? 100} step={param.step ?? 1} />;
    case "int":
      return <IntField {...common} min={param.min} max={param.max} />;
    case "segmented":
      return <Segmented {...common} options={param.choices || []} />;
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
