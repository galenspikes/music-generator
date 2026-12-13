// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useMemo, useState } from "react";

// The Song editor edits the multi-section *arrangement* — the part of a song
// that lives in the YAML (defaults + a list of sections, each with its own
// chord progression, melody, and groove). It round-trips the full document:
// only the fields exposed here are edited, everything else (voices, bass
// config, interrupters, …) is preserved on save. "Generate & Play" renders the
// edited song in memory (POST /api/generate-song) into the shared player.

const MODES = ["major", "minor", "dorian", "phrygian", "lydian", "mixolydian", "locrian"];

const blankSong = () => ({
  title: "Untitled song",
  tempo: 120,
  defaults: { key: "C", mode: "major", instrument: "epiano", satb: "arpeggio", chord_length: "h" },
  sections: [
    { name: "A", repeat: 2, keys: "C::maj7, A::min7, D::min7, G::7", melody: "" },
  ],
});

export default function SongEditor({ currentSong, instruments, params, status, onGenerate, onSaved }) {
  const [song, setSong] = useState(null);
  const [loadedFrom, setLoadedFrom] = useState(null); // which song name is in the editor
  const [saveMsg, setSaveMsg] = useState("");

  const instrOptions = useMemo(
    () => (instruments || []).map((x) => (typeof x === "string" ? x : x.value || x.name || x.id)).filter(Boolean),
    [instruments]
  );

  // The engine's own choices for a parameter, from the schema.
  const choicesOf = (name) => params.find((p) => p.name === name)?.choices || [];

  // Load the raw arrangement for the current song the first time we open it (or
  // when the app switches songs). If nothing is loaded, start from a blank one.
  useEffect(() => {
    if (song && loadedFrom === (currentSong || "__blank__")) return;
    if (currentSong) {
      fetch(`/api/songs/${currentSong}/raw`)
        .then((r) => r.json())
        .then((d) => {
          const doc = d.song && d.song.sections ? d.song : blankSong();
          setSong(doc);
          setLoadedFrom(currentSong);
        })
        .catch(() => { setSong(blankSong()); setLoadedFrom(currentSong); });
    } else {
      setSong(blankSong());
      setLoadedFrom("__blank__");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentSong]);

  if (!song) return <section className="song-editor"><div className="song-empty">Loading…</div></section>;

  const sections = song.sections || [];
  const defaults = song.defaults || {};
  const busy = status === "generating";

  // --- immutable updates (unknown fields are always preserved) ---------------
  const setTop = (k, v) => setSong((s) => ({ ...s, [k]: v }));
  const setDefault = (k, v) => setSong((s) => ({ ...s, defaults: { ...(s.defaults || {}), [k]: v } }));
  const setSection = (i, patch) =>
    setSong((s) => ({ ...s, sections: s.sections.map((sec, j) => (j === i ? { ...sec, ...patch } : sec)) }));
  const setSectionPerc = (i, k, v) =>
    setSection(i, { perc: { ...((sections[i] || {}).perc || {}), [k]: v } });

  const addSection = () =>
    setSong((s) => ({
      ...s,
      sections: [...s.sections, { name: `Section ${s.sections.length + 1}`, repeat: 1, keys: "", melody: "" }],
    }));
  const removeSection = (i) => setSong((s) => ({ ...s, sections: s.sections.filter((_, j) => j !== i) }));
  const dupSection = (i) =>
    setSong((s) => {
      const copy = JSON.parse(JSON.stringify(s.sections[i]));
      copy.name = `${copy.name || "Section"} copy`;
      const next = [...s.sections];
      next.splice(i + 1, 0, copy);
      return { ...s, sections: next };
    });
  const moveSection = (i, dir) =>
    setSong((s) => {
      const j = i + dir;
      if (j < 0 || j >= s.sections.length) return s;
      const next = [...s.sections];
      [next[i], next[j]] = [next[j], next[i]];
      return { ...s, sections: next };
    });

  const save = async () => {
    setSaveMsg("");
    try {
      const nm = (song.title || "song").trim() || "song";
      const res = await fetch(`/api/songs/${encodeURIComponent(nm)}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ song }),
      });
      if (!res.ok) {
        const j = await res.json().catch(() => ({}));
        throw new Error(j.detail || `HTTP ${res.status}`);
      }
      const data = await res.json();
      setLoadedFrom(data.name);
      setSaveMsg(`saved as “${data.name}”`);
      onSaved && onSaved(data.name);
      setTimeout(() => setSaveMsg(""), 3000);
    } catch (e) {
      setSaveMsg(`save failed: ${e.message}`);
    }
  };

  return (
    <section className="song-editor">
      <div className="song-toolbar">
        <input
          className="song-title-input"
          value={song.title || ""}
          placeholder="song title"
          onChange={(e) => setTop("title", e.target.value)}
        />
        <label className="song-tempo">
          <span>♩=</span>
          <input
            type="number" min="20" max="300" value={song.tempo ?? 120}
            onChange={(e) => setTop("tempo", Number(e.target.value))}
          />
        </label>
        <div className="song-toolbar-actions">
          {saveMsg && <span className="song-savemsg">{saveMsg}</span>}
          <button className="song-btn" onClick={save}>Save</button>
          <button className="song-btn primary" onClick={() => onGenerate(song)} disabled={busy}>
            {busy ? "Rendering…" : "▸ Generate & Play"}
          </button>
        </div>
      </div>

      <div className="song-defaults">
        <div className="song-defaults-label">Defaults</div>
        <Field label="key" value={defaults.key ?? "C"} onChange={(v) => setDefault("key", v)} />
        <Field label="mode" value={defaults.mode ?? "major"} onChange={(v) => setDefault("mode", v)} list={MODES} listId="modes" />
        <Field label="instrument" value={defaults.instrument ?? "epiano"} onChange={(v) => setDefault("instrument", v)} list={instrOptions} listId="instrs" />
        <Field label="voicing" value={defaults.satb ?? "arpeggio"} onChange={(v) => setDefault("satb", v)} list={choicesOf("satb_style")} listId="satb" />
        <Field label="chord len" value={defaults.chord_length ?? "h"} onChange={(v) => setDefault("chord_length", v)} list={choicesOf("chord_len")} listId="clen" />
      </div>

      <div className="song-sections">
        {sections.map((sec, i) => (
          <div className="song-section" key={i}>
            <div className="song-section-head">
              <input
                className="song-section-name"
                value={sec.name || ""}
                placeholder={`Section ${i + 1}`}
                onChange={(e) => setSection(i, { name: e.target.value })}
              />
              <label className="song-inline-num">×
                <input type="number" min="1" max="64" value={sec.repeat ?? 1}
                  onChange={(e) => setSection(i, { repeat: Number(e.target.value) })} />
              </label>
              <label className="song-inline-num" title="tempo override (blank = song tempo)">♩
                <input type="number" min="20" max="300" value={sec.tempo ?? ""} placeholder="—"
                  onChange={(e) => setSection(i, { tempo: e.target.value === "" ? undefined : Number(e.target.value) })} />
              </label>
              <div className="song-section-ctrls">
                <button title="move up" onClick={() => moveSection(i, -1)} disabled={i === 0}>↑</button>
                <button title="move down" onClick={() => moveSection(i, 1)} disabled={i === sections.length - 1}>↓</button>
                <button title="duplicate" onClick={() => dupSection(i)}>⧉</button>
                <button title="delete" className="danger" onClick={() => removeSection(i)} disabled={sections.length === 1}>✕</button>
              </div>
            </div>

            <label className="song-field">
              <span>chords</span>
              <textarea className="mono" rows={2} value={sec.keys || ""} placeholder="C::maj7, A::min7, D::min7, G::7"
                onChange={(e) => setSection(i, { keys: e.target.value })} />
            </label>
            <label className="song-field">
              <span>melody</span>
              <textarea className="mono" rows={2} value={sec.melody || ""} placeholder="scale degrees, e.g. q1 q2 q3 h5  (blank = no lead)"
                onChange={(e) => setSection(i, { melody: e.target.value })} />
            </label>

            <details className="song-advanced">
              <summary>groove</summary>
              <label className="song-field">
                <span>perc pattern</span>
                <input className="mono" value={(sec.perc && sec.perc.main) || ""} placeholder="e.g. ebg,eg,ecg,eg  (blank = song default)"
                  onChange={(e) => setSectionPerc(i, "main", e.target.value)} />
              </label>
              <label className="song-field">
                <span>fill rate</span>
                <input type="number" step="0.05" min="0" max="1" value={(sec.perc && sec.perc.fill_rate) ?? ""}
                  placeholder="0–1"
                  onChange={(e) => setSectionPerc(i, "fill_rate", e.target.value === "" ? undefined : Number(e.target.value))} />
              </label>
            </details>
          </div>
        ))}
        <button className="song-add" onClick={addSection}>+ Add section</button>
      </div>
    </section>
  );
}

function Field({ label, value, onChange, list, listId }) {
  return (
    <label className="song-deffield">
      <span>{label}</span>
      <input
        className="mono" value={value} list={list ? listId : undefined}
        onChange={(e) => onChange(e.target.value)}
      />
      {list && (
        <datalist id={listId}>
          {list.map((o) => <option key={o} value={o} />)}
        </datalist>
      )}
    </label>
  );
}
