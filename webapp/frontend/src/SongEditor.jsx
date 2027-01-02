// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useMemo, useState } from "react";
import { Segmented, Toggle } from "./controls.jsx";
import { SEND_LABEL, parseMix, startingMix } from "./Mixer.jsx";
import { PercList } from "./PercEditor.jsx";
import { friendlyError, AS_TYPED } from "./util.js";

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
// A setting that can move: a number, or a path "start:end" across the section
// (song-format.md, "Paths"). Text that is neither goes to the engine, which says so.
const numberOrPath = (e) => {
  const text = e.target.value.trim();
  if (text === "" || text.includes(":")) return text || undefined;
  return Number.isNaN(Number(text)) ? text : Number(text);
};
// Where a setting is at a section's end: a path's end, or the number.
const endOf = (value) => Number(String(value).split(":").pop());
const PATH_HINT = "a number, or start:end to move from one to the other across the section";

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
const NO_LEAD = "Does nothing while this section has no lead.";
const mixSet = (mix) => Object.values(mix || {}).reduce((n, sends) => n + Object.keys(sends || {}).length, 0);
const REGISTERS = ["low", "mid", "high"];

// A section's lead, its own laid over the song's (a section's `lead: null` has none).
const leadOf = (songLead, lead) =>
  lead === null ? null : lead || songLead ? { ...(songLead || {}), ...(lead || {}) } : null;
const PEDAL_HINT = "The sustain pedal on the voices: off; held down for the whole section; "
  + "or lifted at each chord and pressed again a 32nd note later.";
const NOTHING_NEXT = "Does nothing on the last section: nothing comes after it.";
// A section's beats win over its × (arrangement._section_beats).
const BEATS_SET = "Does nothing while beats is set.";

// What each section's empty mix boxes play, as the engine sends it
// (arrangement.build_events): the song-wide value, sent at every section, or else
// what the sections before left, from where each part starts.
const mixShown = (sections, wide, start) => {
  let playing = start;
  return sections.map((sec) => {
    const shown = Object.fromEntries(Object.entries(playing).map(([part, sends]) =>
      [part, Object.fromEntries(Object.entries(sends).map(([send, v]) => [send, wide[part]?.[send] ?? v]))]));
    playing = Object.fromEntries(Object.entries(shown).map(([part, sends]) =>
      [part, { ...sends, ...Object.fromEntries(Object.entries(sec.mix?.[part] || {})
        .filter(([, v]) => v != null).map(([send, v]) => [send, endOf(v)])) }]));
    return shown;
  });
};

// Whether the song on screen is the one that plays: the draft's `inPatch` is the
// version the patch plays, if it plays this song (usePatch).
const playsLine = ({ song, inPatch }) =>
  !inPatch ? "Not playing yet: ▸ Generate & Play puts it in place of what plays now."
    : song === inPatch.song ? "Playing on the Listen tab."
      : "Changed since it last played: ▸ Generate & Play plays the changes.";

// A song written with blocks and form opens as the sections it plays (/api/song/open).
const WRITTEN_OUT = {
  form: "Written with blocks and form: shown, and saved, as its sections.",
  form_over_sections: "Written with blocks and form: shown, and saved, as its sections. "
    + "Its own sections list, which the form replaces, is left out.",
};

// A song file can name a SoundFont on the computer it was written on, which the
// browser can't reach: the instrument plays its own (one-sound.md).
const ownSoundFont = (font) =>
  `This song asks for the SoundFont ${String(font).split(/[\\/]/).pop()}: the instrument `
  + "plays its own, chosen in the top bar.";

// A song whose form is set going by a rule (choose, shuffle, walk, a range of times)
// opens as it is: the Song tab shows what the take that plays drew, not for editing.
const RULE_LINE = "Set going by a rule: each take draws its form; edit the rule in the file.";

// A section with a process changes its melody, chords or drums each pass.
const PROCESSED = { melody: "melody changes", keys: "chords change", drums: "drums change" };
const processLine = ({ kind, on }) =>
  `Its ${PROCESSED[on] || on} each pass, by ${kind}: edit the process in the song file.`;

// A song's layers, listed: each one's name, what plays it and how long its steps last.
// They're edited in the song file; everything here keeps them as they are.
const LAYERS_LINE = "Edited in the song file. Changes here, Save song and ⤓ .yml keep them as they are.";
// A layer whose steps are set going by a rule (a cell's name, times, choose, shuffle,
// walk) has no one length: each take draws its own. A step with a process and no beats
// lasts one run of it.
const RULED = (step) => !step || typeof step !== "object" || "times" in step
  || (Object.keys(step).length === 1 && ["choose", "shuffle", "walk"].includes(Object.keys(step)[0]))
  || (Object.keys(step).length === 1 && typeof Object.values(step)[0] === "object" && !("perc" in step));
const layerLength = (steps) => steps.some(RULED) ? "drawn each take"
  : steps.some((step) => !(Number(step.beats) > 0)) ? "as long as its processes run"
    : `${steps.reduce((sum, step) => sum + Number(step.beats), 0)} beats`;
const layerRows = (layers, instrument) => (Array.isArray(layers) ? layers : []).map((layer, i) => {
  const steps = Array.isArray(layer?.steps) ? layer.steps : [];
  const drums = [...steps, ...Object.values(layer?.cells || {})].some((step) => step?.perc);
  return {
    name: String(layer?.name ?? `Layer ${i + 1}`),
    plays: drums ? "drums" : String(layer?.instrument ?? instrument),
    long: layerLength(steps),
  };
});

// What ⤓ .yml writes: the song as it plays (usePatch.exportSongFile).
const NOTHING_PLAYS = "Nothing plays this song yet: ▸ Generate & Play first.";
const exportedLine = ({ fileName, unplayed }) => unplayed
  ? `wrote ${fileName} as it plays: your changes since it last played aren't in it (▸ Generate & Play first)`
  : `wrote ${fileName}`;

export default function SongEditor({ draft, source, onOpen, onEdit, take = [], vocab, params, rackMix, onPlay, onSave, onExport }) {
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

  const byRule = Boolean(song.form); // a form that doesn't draw opens written out
  const sections = byRule ? [] : song.sections || [];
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
  // A section's lead: on writes `lead:` into it (empty, it plays the song's or the
  // engine's defaults), off takes it out, or turns the song's off for this section.
  const setLead = (i, on) => setSection(i, { lead: on ? (defaults.lead ? undefined : {}) : defaults.lead ? null : undefined });
  const setLeadField = (i, k, v) => setSection(i, { lead: { ...(sections[i].lead || {}), [k]: v } });
  // A section's own mix: a part's send set, or emptied (the song-wide or carried-on value).
  const setMix = (i, part, send, v) => {
    const mix = { ...sections[i].mix, [part]: { ...sections[i].mix?.[part], [send]: v } };
    if (v === undefined) delete mix[part][send];
    if (!Object.keys(mix[part]).length) delete mix[part];
    setSection(i, { mix: Object.keys(mix).length ? mix : undefined });
  };
  // The song-wide mix and Width: the rack's, while this is the song it plays (the rack
  // can change them), or else the song's own.
  const wideMix = draft.inPatch ? parseMix(rackMix.mix) : defaults.mix || {};
  const spread = draft.inPatch ? rackMix.panSpread : defaults.pan_spread ?? 0;
  const shownMix = mixShown(sections, wideMix, startingMix(vocab.mix, spread));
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

  const exportFile = async () => {
    setSaveMsg("");
    try {
      const exported = await onExport();
      setSaveMsg(exportedLine(exported));
      setTimeout(() => setSaveMsg(""), exported.unplayed ? 8000 : 3000);
    } catch (e) {
      setSaveMsg(`export failed: ${friendlyError(e.message).message}`);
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
          <button className="song-btn" onClick={exportFile} disabled={!draft.inPatch}
            title={draft.inPatch ? "Download this song as a song file (.yml), as it plays, for the command line"
              : NOTHING_PLAYS}>⤓ .yml</button>
          <button className="song-btn primary" onClick={onPlay}>▸ Generate & Play</button>
        </div>
        <p className="song-plays">{playsLine(draft)}</p>
        {draft.writtenOut && <p className="song-plays song-written-out">{WRITTEN_OUT[draft.writtenOut]}</p>}
        {byRule && <p className="song-plays song-by-rule">{RULE_LINE}</p>}
        {song.soundfont && <p className="song-plays song-own-soundfont">{ownSoundFont(song.soundfont)}</p>}
      </div>

      <div className="song-defaults">
        <div className="song-defaults-label">Defaults</div>
        <Field label="key" value={defaults.key} placeholder="from chords" onChange={(v) => setDefault("key", v)} />
        <Field label="mode" value={defaults.mode} placeholder="from chords" onChange={(v) => setDefault("mode", v)} list={MODES} listId="modes" />
        <Field label="instrument" value={defaults.instrument} placeholder={paramOf("instrument").default} onChange={(v) => setDefault("instrument", v)} list={instrOptions} listId="instrs" />
        <Field label="voicing" value={defaults.satb} placeholder={paramOf("satb_style").default} onChange={(v) => setDefault("satb", v)} list={paramOf("satb_style").choices} listId="satb" />
        <Field label="chord len" value={defaults.chord_length} placeholder={paramOf("chord_len").default} onChange={(v) => setDefault("chord_length", v)} list={paramOf("chord_len").choices} listId="clen" />
        <Field label="feel" value={defaults.feel} placeholder="none" onChange={(v) => setDefault("feel", v)} list={feels} listId="feels" />
        <Field label="pedal" value={defaults.pedal} placeholder={paramOf("pedal").default} onChange={(v) => setDefault("pedal", v)} list={paramOf("pedal").choices} listId="pedals" />
      </div>

      <div className="song-sections">
        {sections.map((sec, i) => {
          const filled = hasFills(defaults.perc, sec.perc);
          const last = i === sections.length - 1;
          const lead = leadOf(defaults.lead, sec.lead);
          const leadIdle = lead ? "" : " idle";
          const named = sec.name || `Section ${i + 1}`; // what its buttons say they act on
          return (
            <div className="song-section" key={i}>
              <div className="song-section-head">
                <input
                  className="song-section-name"
                  value={sec.name || ""}
                  placeholder={`Section ${i + 1}`}
                  onChange={(e) => setSection(i, { name: e.target.value })}
                />
                <label className={"song-inline-num" + (sec.beats != null ? " idle" : "")}
                  title={sec.beats != null ? BEATS_SET : "times through the chords"}>×
                  <input type="number" min="1" max="64" value={sec.repeat ?? ""} placeholder="1"
                    onChange={(e) => setSection(i, { repeat: numberOf(e) })} />
                </label>
                <label className="song-inline-num song-section-beats" title="length in beats (blank = × times through the chords)">beats
                  <input type="number" min="1" max="40000" value={sec.beats ?? ""} placeholder="—"
                    onChange={(e) => setSection(i, { beats: numberOf(e) })} />
                </label>
                <label className="song-inline-num" title={`tempo override (blank = song tempo): ${PATH_HINT}`}>♩
                  <input {...AS_TYPED} className="path" value={sec.tempo ?? ""} placeholder="—"
                    onChange={(e) => setSection(i, { tempo: numberOrPath(e) })} />
                </label>
                <div className="song-section-ctrls">
                  <button title="move up" aria-label={`Move ${named} up`} onClick={() => moveSection(i, -1)} disabled={i === 0}>↑</button>
                  <button title="move down" aria-label={`Move ${named} down`} onClick={() => moveSection(i, 1)} disabled={i === sections.length - 1}>↓</button>
                  <button title="duplicate" aria-label={`Duplicate ${named}`} onClick={() => dupSection(i)}>⧉</button>
                  <button title="delete" aria-label={`Take out ${named}`} className="danger" onClick={() => removeSection(i)} disabled={sections.length === 1}>✕</button>
                </div>
              </div>

              {sec.process && <p className="song-plays song-process">{processLine(sec.process)}</p>}
              <label className="song-field">
                <span>chords</span>
                <textarea {...AS_TYPED} className="mono" rows={2} value={sec.keys || ""} placeholder="C::maj7, A::min9, D::min7, G::13"
                  onChange={(e) => setSection(i, { keys: e.target.value })} />
              </label>
              <label className="song-field">
                <span>melody</span>
                <textarea {...AS_TYPED} className="mono" rows={2} value={sec.melody || ""}
                  placeholder={defaults.melody || "scale degrees, e.g. q1 q2 q3 h5  (blank = no melody)"}
                  onChange={(e) => setSection(i, { melody: textOf(e) })} />
              </label>
              <div className="song-field song-pedal" title={PEDAL_HINT}>
                <span>pedal</span>
                {/* The song's own, unless the section says otherwise: choosing it again clears the section's. */}
                <Segmented label={`${named}'s sustain pedal`} options={paramOf("pedal").choices}
                  value={sec.pedal ?? defaults.pedal ?? paramOf("pedal").default}
                  onChange={(v) => setSection(i, { pedal: v === (defaults.pedal ?? paramOf("pedal").default) ? undefined : v })} />
              </div>

              <details className="song-advanced">
                <summary>groove</summary>
                <label className="song-field">
                  <span>feel</span>
                  <input {...AS_TYPED} className="mono" value={sec.feel || ""} list="feels" placeholder={defaults.feel || "none"}
                    onChange={(e) => setSection(i, { feel: textOf(e) })} />
                </label>
                <label className="song-field">
                  <span>perc pattern</span>
                  <input {...AS_TYPED} className="mono" value={sec.perc?.main || ""}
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
                  <input {...AS_TYPED} className="mono path" value={(sec.perc && sec.perc.fill_rate) ?? ""}
                    placeholder="0–1, or start:end" title={PATH_HINT}
                    onChange={(e) => setSectionPerc(i, "fill_rate", numberOrPath(e))} />
                </label>
                <div className="song-transition">
                  <label className={"song-field" + (filled ? "" : " idle")} title={filled ? undefined : NO_FILLS}>
                    <span>fill at the end, beats</span>
                    <input type="number" min="1" value={sec.transition?.fill ?? ""} placeholder="none"
                      onChange={(e) => setTransition(i, "fill", numberOf(e))} />
                  </label>
                  <div className={"song-field" + (last ? " idle" : "")} title={last ? NOTHING_NEXT : undefined}>
                    <span>crash on the next section</span>
                    <Toggle value={Boolean(sec.transition?.crash)}
                      onChange={(on) => setTransition(i, "crash", on || undefined)} />
                  </div>
                </div>
              </details>

              <details className="song-advanced song-lead">
                <summary>lead <span className="song-fold-state">{lead ? String(lead.instrument ?? paramOf("lead_instrument").default) : "off"}</span></summary>
                <div className="song-field">
                  <span>plays a lead</span>
                  <Toggle value={Boolean(lead)} onChange={(on) => setLead(i, on)} label="lead" />
                </div>
                <label className={"song-field" + leadIdle} title={lead ? undefined : NO_LEAD}>
                  <span>sound</span>
                  <input {...AS_TYPED} className="mono" value={sec.lead?.instrument ?? ""} list="instrs" disabled={!lead}
                    placeholder={String(defaults.lead?.instrument ?? paramOf("lead_instrument").default)}
                    onChange={(e) => setLeadField(i, "instrument", textOf(e))} />
                </label>
                <label className={"song-field" + leadIdle} title={lead ? undefined : NO_LEAD}>
                  <span>motif</span>
                  <input {...AS_TYPED} className="mono" value={sec.lead?.motif ?? ""} disabled={!lead}
                    placeholder={defaults.lead?.motif || `${paramOf("lead_motif").empty}, e.g. q1 e2 e3 h5`}
                    onChange={(e) => setLeadField(i, "motif", textOf(e))} />
                </label>
                <div className="song-lead-numbers">
                  <label className={"song-field" + leadIdle} title={lead ? undefined : NO_LEAD}>
                    <span>busy</span>
                    <input {...AS_TYPED} className="mono path" value={sec.lead?.density ?? ""} disabled={!lead} title={PATH_HINT}
                      placeholder={String(defaults.lead?.density ?? paramOf("lead_density").default)}
                      onChange={(e) => setLeadField(i, "density", numberOrPath(e))} />
                  </label>
                  <label className={"song-field" + leadIdle} title={lead ? undefined : NO_LEAD}>
                    <span>silences</span>
                    <input {...AS_TYPED} className="mono path" value={sec.lead?.rests ?? ""} disabled={!lead} title={PATH_HINT}
                      placeholder={String(defaults.lead?.rests ?? paramOf("lead_rests").default)}
                      onChange={(e) => setLeadField(i, "rests", numberOrPath(e))} />
                  </label>
                  <label className={"song-field" + leadIdle} title={lead ? undefined : NO_LEAD}>
                    <span>register</span>
                    <input {...AS_TYPED} className="mono" value={sec.lead?.register ?? ""} list="registers" disabled={!lead}
                      placeholder={defaults.lead?.register || paramOf("lead_register").default}
                      onChange={(e) => setLeadField(i, "register", textOf(e))} />
                  </label>
                </div>
              </details>

              <details className="song-advanced song-mix">
                <summary>mix <span className="song-fold-state">{mixSet(sec.mix) ? `${mixSet(sec.mix)} set` : "nothing set"}</span></summary>
                <div className="song-mix-grid">
                  <span />
                  {vocab.mix.sends.map((send) => <span key={send} className="song-mix-send">{SEND_LABEL[send]}</span>)}
                  {vocab.mix.parts.map((part) => {
                    const silent = part === "lead" && !lead;
                    return (
                      <React.Fragment key={part}>
                        <span className={"song-mix-part" + (silent ? " idle" : "")} title={silent ? NO_LEAD : undefined}>{part}</span>
                        {vocab.mix.sends.map((send) => (
                          <input {...AS_TYPED} key={send} className="mono path" title={`0–127: ${PATH_HINT}`}
                            aria-label={`${part} ${SEND_LABEL[send]}`} value={sec.mix?.[part]?.[send] ?? ""}
                            placeholder={String(shownMix[i][part][send])}
                            onChange={(e) => setMix(i, part, send, numberOrPath(e))} />
                        ))}
                      </React.Fragment>
                    );
                  })}
                </div>
              </details>
            </div>
          );
        })}
        {byRule ? (
          <div className="song-layers song-take">
            <div className="song-defaults-label">This take</div>
            {draft.inPatch && take.length ? (
              <div className="song-layer-list">
                {take.map((sec, i) => (
                  <div className="song-layer" key={i}>
                    <span className="song-layer-name">{sec.name}</span>
                    <span>{sec.beats} beats</span>
                    <span>{sec.keys}</span>
                  </div>
                ))}
              </div>
            ) : <p className="song-plays">Its sections show here once it plays.</p>}
          </div>
        ) : <button className="song-add" onClick={addSection}>+ Add section</button>}
        <datalist id="registers">{REGISTERS.map((r) => <option key={r} value={r} />)}</datalist>
      </div>

      {song.layers?.length > 0 && (
        <div className="song-layers">
          <div className="song-defaults-label">Layers</div>
          <div className="song-layer-list">
            {layerRows(song.layers, defaults.instrument ?? paramOf("instrument").default).map((row, i) => (
              <div className="song-layer" key={i}>
                <span className="song-layer-name">{row.name}</span>
                <span>{row.plays}</span>
                <span>{row.long}</span>
              </div>
            ))}
          </div>
          <p className="song-plays">{LAYERS_LINE}</p>
        </div>
      )}
    </section>
  );
}

function Field({ label, value, placeholder, onChange, list, listId }) {
  return (
    <label className="song-deffield">
      <span>{label}</span>
      <input {...AS_TYPED}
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
