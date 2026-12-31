// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useMemo, useState } from "react";

/* The friendly short aliases (epiano, strings, ...) stay a plain text+datalist
   field — quick to type, and still accepts a raw GM number. "browse" reveals
   the full 128-instrument GM catalog grouped by family, filterable, with a
   preview button per instrument and on the current selection. */
export function InstrumentPicker({ value, label, instruments, catalog = [], onChange,
                                  onPreview, previewing }) {
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState("");

  const groups = useMemo(() => {
    const q = filter.trim().toLowerCase();
    const byFamily = new Map();
    for (const entry of catalog) {
      if (q && !entry.name.toLowerCase().includes(q) &&
          !entry.family.toLowerCase().includes(q)) continue;
      if (!byFamily.has(entry.family)) byFamily.set(entry.family, []);
      byFamily.get(entry.family).push(entry);
    }
    return byFamily;
  }, [catalog, filter]);

  const current = String(value ?? "").trim().toLowerCase();

  return (
    <div className="instrument-picker">
      <div className="instrument-row">
        <input
          className="textfield mono" list="instrument-list"
          value={value ?? ""} spellCheck={false} aria-label={label}
          placeholder="epiano, strings, 0–127…"
          onChange={(e) => onChange(e.target.value)}
        />
        <button className="preview-btn" title="preview this sound" aria-label={`Preview ${value || label}`}
          disabled={previewing || !value} onClick={() => onPreview(value)}>
          {previewing ? "…" : "▶"}
        </button>
        <button className={"browse-toggle" + (open ? " on" : "")}
          onClick={() => setOpen((o) => !o)}>
          {open ? "close" : "browse ▾"}
        </button>
      </div>
      <datalist id="instrument-list">
        {instruments.map((name) => <option key={name} value={name} />)}
      </datalist>
      {open && (
        <div className="instrument-browser">
          <input
            className="textfield mono" placeholder="filter by name or family…"
            value={filter} onChange={(e) => setFilter(e.target.value)}
          />
          <div className="instrument-groups">
            {groups.size === 0 && <div className="instrument-empty">no matches</div>}
            {[...groups.entries()].map(([family, entries]) => (
              <div className="instrument-group" key={family}>
                <div className="instrument-group-label">{family}</div>
                <div className="instrument-group-items">
                  {entries.map((e) => (
                    <button
                      key={e.program}
                      className={"ichip" + (current === e.name.toLowerCase() ? " on" : "")}
                      title={`GM ${e.program}`}
                      onClick={() => onChange(e.name)}
                    >
                      <span
                        className="ichip-play"
                        title={`preview ${e.name}`}
                        onClick={(ev) => { ev.stopPropagation(); onPreview(e.name); }}
                      >▶</span>
                      {e.name}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

const VOICES = ["soprano", "alto", "tenor", "bass"];

/** S·A·T·B (--voice-instrument VOICE=NAME): a voice's own sound, as four compact pickers
 *  instead of the generic "type VOICE=NAME, hit enter" taglist. An empty box shows in grey
 *  the sound that plays that voice, `sound` (the Sound control's). */
export function VoiceInstrumentPicker({ value = [], instruments, sound, onChange, onPreview }) {
  const map = {};
  for (const entry of value || []) {
    const s = String(entry);
    const eq = s.indexOf("=");
    if (eq > 0) map[s.slice(0, eq).trim()] = s.slice(eq + 1).trim();
  }
  const setVoice = (voice, name) => {
    const next = VOICES
      .map((v) => [v, v === voice ? name : map[v]])
      .filter(([, n]) => n)
      .map(([v, n]) => `${v}=${n}`);
    onChange(next);
  };
  return (
    <div className="voice-instruments">
      {VOICES.map((voice) => (
        <div className="voice-row" key={voice}>
          <span className="voice-name">{voice}</span>
          <input
            className="textfield mono" list="instrument-list"
            value={map[voice] || ""} spellCheck={false} aria-label={voice}
            placeholder={sound}
            onChange={(e) => setVoice(voice, e.target.value)}
          />
          {map[voice] && (
            <button className="preview-btn" title={`preview ${voice}`} aria-label={`Preview ${voice}: ${map[voice]}`}
              onClick={() => onPreview(map[voice])}>▶</button>
          )}
        </div>
      ))}
    </div>
  );
}
