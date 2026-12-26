// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useMemo, useState } from "react";
import { Toggle } from "./controls.jsx";
import { PercList } from "./PercEditor.jsx";

// The Song editor edits the multi-section *arrangement* — the part of a song
// that lives in the YAML (defaults + a list of sections, each with its own
// chord progression, melody, and groove). It round-trips the full document:
// only the fields exposed here are edited, everything else (voices, bass
// config, interrupters, …) is preserved. The document is the patch's draft
// (usePatch): this component only shows it and changes it. `source` is where the
// patch's song comes from, if it plays one.

// An emptied field is a setting the song doesn't have: it plays the default,
// which is what the empty field shows in grey.
const textOf = (e) => e.target.value || undefined;
const numberOf = (e) => (e.target.value === "" ? undefined : Number(e.target.value));

const MODES = ["major", "minor", "dorian", "phrygian", "lydian", "mixolydian", "locrian"];

// Whether a section's drums have fill patterns to play, its own laid over the song's
// as the engine does (arrangement._lay_over): fill patterns, or a library groove or
// stages, which bring their own. Without them a fill rate plays the main pattern
// unchanged, and the engine warns.
const hasFills = (songPerc = {}, perc = {}) => {
  const replaced = perc.main != null ? ["main_key", "stages"] : perc.main_key ? ["stages"] : [];
  const merged = { ...songPerc, ...perc };
  for (const key of replaced) if (!(key in perc)) delete merged[key];
  return ["interrupters", "interrupter_keys", "stages"].some((k) => merged[k]?.length > 0)
    || Boolean(merged.main_key);
};
const NO_FILLS = "Does nothing without fill patterns to play.";
const NOTHING_NEXT = "Does nothing on the last section: nothing comes after it.";

// Whether the song on screen is the one that plays: the draft's `inPatch` is the
// version the patch plays, if it plays this song (usePatch).
const playsLine = ({ song, inPatch }) =>
  !inPatch ? "Not playing yet: ▸ Generate & Play puts it in place of what plays now."
    : song === inPatch.song ? "Playing on the Listen tab."
      : "Changed since it last played: ▸ Generate & Play plays the changes.";

export default function SongEditor({ draft, source, onOpen, onEdit, vocab, params, onPlay, onSave }) {
  const [openError, setOpenError] = useState("");
  const [saveMsg, setSaveMsg] = useState("");
  const song = draft?.song;

  const instrOptions = useMemo(
    () => (vocab.instruments || []).map((x) => (typeof x === "string" ? x : x.value || x.name || x.id)).filter(Boolean),
    [vocab.instruments]
  );
  const feels = Object.keys(vocab.feels);

  // The engine's own choices and default for a parameter, from the schema.
  const paramOf = (name) => params.find((p) => p.name === name) || {};

  // Nothing open yet, or another song was loaded: open the patch's song.
  useEffect(() => {
    if (song) return undefined;
    let stale = false;
    setOpenError("");
    onOpen().catch((e) => { if (!stale) setOpenError(e.message); });
    return () => { stale = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [!song, source]);

  if (!song) {
    return (
      <section className="song-editor">
        <div className="song-empty">{openError ? `Couldn't open this song: ${openError}` : "Loading…"}</div>
      </section>
    );
  }

  const sections = song.sections || [];
  const defaults = song.defaults || {};

  // --- immutable updates (unknown fields are always preserved) ---------------
  const setTop = (k, v) => onEdit((s) => ({ ...s, [k]: v }));
  const setDefault = (k, v) => onEdit((s) => ({ ...s, defaults: { ...(s.defaults || {}), [k]: v } }));
  const setSection = (i, patch) =>
    onEdit((s) => ({ ...s, sections: s.sections.map((sec, j) => (j === i ? { ...sec, ...patch } : sec)) }));
  const setSectionPerc = (i, k, v) => {
    const perc = { ...sections[i].perc, [k]: v };
    const isSet = Object.values(perc).some((value) => value !== undefined);
    setSection(i, { perc: isSet ? perc : undefined });
  };
  // A transition into the next section: a fill at the end, a crash on its first beat.
  const setTransition = (i, k, v) => {
    const transition = { ...sections[i].transition, [k]: v };
    const isSet = Object.values(transition).some((value) => value !== undefined);
    setSection(i, { transition: isSet ? transition : undefined });
  };

  const addSection = () =>
    onEdit((s) => ({
      ...s,
      sections: [...(s.sections || []), { name: `Section ${(s.sections || []).length + 1}`, repeat: 1, keys: "" }],
    }));
  const removeSection = (i) => onEdit((s) => ({ ...s, sections: s.sections.filter((_, j) => j !== i) }));
  const dupSection = (i) =>
    onEdit((s) => {
      const copy = JSON.parse(JSON.stringify(s.sections[i]));
      copy.name = `${copy.name || "Section"} copy`;
      const next = [...s.sections];
      next.splice(i + 1, 0, copy);
      return { ...s, sections: next };
    });
  const moveSection = (i, dir) =>
    onEdit((s) => {
      const j = i + dir;
      if (j < 0 || j >= s.sections.length) return s;
      const next = [...s.sections];
      [next[i], next[j]] = [next[j], next[i]];
      return { ...s, sections: next };
    });

  const save = async () => {
    setSaveMsg("");
    try {
      const title = await onSave();
      setSaveMsg(title ? `saved as “${title}”` : "not saved");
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
            type="number" min="20" max="300" value={song.tempo ?? ""} placeholder={paramOf("bpm").default}
            onChange={(e) => setTop("tempo", numberOf(e))}
          />
        </label>
        <div className="song-toolbar-actions">
          {saveMsg && <span className="song-savemsg">{saveMsg}</span>}
          <button className="song-btn" onClick={save}>Save song</button>
          <button className="song-btn primary" onClick={onPlay}>▸ Generate & Play</button>
        </div>
        <p className="song-plays">{playsLine(draft)}</p>
      </div>

      <div className="song-defaults">
        <div className="song-defaults-label">Defaults</div>
        <Field label="key" value={defaults.key} placeholder="from chords" onChange={(v) => setDefault("key", v)} />
        <Field label="mode" value={defaults.mode} placeholder="from chords" onChange={(v) => setDefault("mode", v)} list={MODES} listId="modes" />
        <Field label="instrument" value={defaults.instrument} placeholder={paramOf("instrument").default} onChange={(v) => setDefault("instrument", v)} list={instrOptions} listId="instrs" />
        <Field label="voicing" value={defaults.satb} placeholder={paramOf("satb_style").default} onChange={(v) => setDefault("satb", v)} list={paramOf("satb_style").choices} listId="satb" />
        <Field label="chord len" value={defaults.chord_length} placeholder={paramOf("chord_len").default} onChange={(v) => setDefault("chord_length", v)} list={paramOf("chord_len").choices} listId="clen" />
        <Field label="feel" value={defaults.feel} placeholder="none" onChange={(v) => setDefault("feel", v)} list={feels} listId="feels" />
      </div>

      <div className="song-sections">
        {sections.map((sec, i) => {
          const filled = hasFills(defaults.perc, sec.perc);
          const last = i === sections.length - 1;
          return (
            <div className="song-section" key={i}>
              <div className="song-section-head">
                <input
                  className="song-section-name"
                  value={sec.name || ""}
                  placeholder={`Section ${i + 1}`}
                  onChange={(e) => setSection(i, { name: e.target.value })}
                />
                <label className="song-inline-num">×
                  <input type="number" min="1" max="64" value={sec.repeat ?? ""} placeholder="1"
                    onChange={(e) => setSection(i, { repeat: numberOf(e) })} />
                </label>
                <label className="song-inline-num" title="tempo override (blank = song tempo)">♩
                  <input type="number" min="20" max="300" value={sec.tempo ?? ""} placeholder="—"
                    onChange={(e) => setSection(i, { tempo: numberOf(e) })} />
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
                <textarea className="mono" rows={2} value={sec.keys || ""} placeholder="C::maj7, A::min9, D::min7, G::13"
                  onChange={(e) => setSection(i, { keys: e.target.value })} />
              </label>
              <label className="song-field">
                <span>melody</span>
                <textarea className="mono" rows={2} value={sec.melody || ""}
                  placeholder={defaults.melody || "scale degrees, e.g. q1 q2 q3 h5  (blank = no melody)"}
                  onChange={(e) => setSection(i, { melody: textOf(e) })} />
              </label>

              <details className="song-advanced">
                <summary>groove</summary>
                <label className="song-field">
                  <span>feel</span>
                  <input className="mono" value={sec.feel || ""} list="feels" placeholder={defaults.feel || "none"}
                    onChange={(e) => setSection(i, { feel: textOf(e) })} />
                </label>
                <label className="song-field">
                  <span>perc pattern</span>
                  <input className="mono" value={sec.perc?.main || ""}
                    placeholder={sec.perc?.main === "" ? "no drums" : "e.g. ebg,eg,ecg,eg  (blank = song default)"}
                    onChange={(e) => setSectionPerc(i, "main", textOf(e))} />
                </label>
                <div className="song-field">
                  <span>fill patterns</span>
                  <PercList value={sec.perc?.interrupters || []} kind="drums" vocab={vocab}
                    onChange={(list) => setSectionPerc(i, "interrupters", list.length ? list : undefined)} />
                </div>
                <label className={"song-field" + (filled ? "" : " idle")} title={filled ? undefined : NO_FILLS}>
                  <span>fill rate</span>
                  <input type="number" step="0.05" min="0" max="1" value={(sec.perc && sec.perc.fill_rate) ?? ""}
                    placeholder="0–1"
                    onChange={(e) => setSectionPerc(i, "fill_rate", numberOf(e))} />
                </label>
                <div className="song-transition">
                  <label className={"song-field" + (filled ? "" : " idle")} title={filled ? undefined : NO_FILLS}>
                    <span>fill at the end, bars</span>
                    <input type="number" step="0.5" min="0.5" value={sec.transition?.fill ?? ""} placeholder="none"
                      onChange={(e) => setTransition(i, "fill", numberOf(e))} />
                  </label>
                  <div className={"song-field" + (last ? " idle" : "")} title={last ? NOTHING_NEXT : undefined}>
                    <span>crash on the next section</span>
                    <Toggle value={Boolean(sec.transition?.crash)}
                      onChange={(on) => setTransition(i, "crash", on || undefined)} />
                  </div>
                </div>
              </details>
            </div>
          );
        })}
        <button className="song-add" onClick={addSection}>+ Add section</button>
      </div>
    </section>
  );
}

function Field({ label, value, placeholder, onChange, list, listId }) {
  return (
    <label className="song-deffield">
      <span>{label}</span>
      <input
        className="mono" value={value ?? ""} placeholder={placeholder} list={list ? listId : undefined}
        onChange={(e) => onChange(textOf(e))}
      />
      {list && (
        <datalist id={listId}>
          {list.map((o) => <option key={o} value={o} />)}
        </datalist>
      )}
    </label>
  );
}
