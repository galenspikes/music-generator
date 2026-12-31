// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";
import { Control, Dropdown } from "./controls.jsx";
import HarmonyEditor from "./HarmonyEditor.jsx";
import { InstrumentPicker, VoiceInstrumentPicker } from "./InstrumentPicker.jsx";
import { FillRate, PercList } from "./PercEditor.jsx";

const soundPicker = (v, oc, { vocab, preview }, param) => (
  <InstrumentPicker value={v} label={param.label} instruments={vocab.instruments} catalog={vocab.instrumentCatalog}
    onChange={oc} onPreview={preview.preview} previewing={preview.previewing} />
);

// Settings with an editor of their own instead of the generic control:
// `render(value, onChange, ctx, param)`.
const EDITORS = {
  keys: {
    render: (v, oc, { strike, strikeError, buildFirst }, param) =>
      <HarmonyEditor value={v} onChange={oc} label={param.label} empty={param.empty} strike={strike}
        strikeError={strikeError} buildFirst={buildFirst} />,
  },
  chord_interrupters: { render: (v, oc, { vocab }) => <PercList value={v} kind="chord" onChange={oc} vocab={vocab} /> },
  instrument: { render: soundPicker },
  lead_instrument: { render: soundPicker },
  voice_instrument: {
    render: (v, oc, { vocab, preview, spec }) => (
      <VoiceInstrumentPicker value={v} instruments={vocab.instruments} sound={spec.instrument}
        onChange={oc} onPreview={preview.preview} />
    ),
  },
  perc_ghost_note: {
    render: (v, oc, { vocab }, param) => <Dropdown value={v} onChange={oc} label={param.label}
      options={Object.entries(vocab.drums || {}).map(([letter, d]) => ({ value: letter, label: `${letter} · ${d.label.toLowerCase()}` }))} />,
  },
  perc_fill_rate: { render: (v, oc, _ctx, param) => <FillRate param={param} value={v} onChange={oc} /> },
};

/** What a setting's ? says: its help, and its names in a song file and on the command line. */
export const helpFor = (param) =>
  `${param.help}\n\nIn a song file: ${param.song || "not in song files"} · Command line: ${param.flag}`;

/** One control in its module, with its name: under a knob, switch or row of buttons,
 *  above a wide one. `names` are the settings it shows (one, or a few for Pattern and
 *  Fills); `data-param` is the first, for finding it.
 *
 *  `off` greys it out and locks it: a song decides it. `idle`, the engine's reason it
 *  can't change this take ("does nothing while ..."), greys it out and says why on
 *  hover; it can still be changed. */
export function Cell({ name, label, help, wide = false, off = false, idle, children }) {
  const why = !off && idle ? `${idle[0].toUpperCase()}${idle.slice(1)}.` : undefined;
  const state = (wide ? " wide" : "") + (off ? " off" : "") + (why ? " idle" : "");
  const id = React.useId(); // the name a screen reader gives the group its controls are in
  const name_ = <CellLabel id={id} label={label} help={help} />;
  return (
    <div className={"cell" + state} data-param={name} title={why}>
      {wide && name_}
      <fieldset className="cell-field" disabled={off} aria-labelledby={id}>{children}</fieldset>
      {!wide && name_}
    </div>
  );
}

export function CellLabel({ id, label, help }) {
  return (
    <div className="cell-label">
      <span id={id}>{label}</span>
      {help && <span className="info" data-tip={help} tabIndex={0} role="button" aria-label={help}>?</span>}
    </div>
  );
}

/** A single setting's control: its own editor, or the generic one for its kind. */
export function ParamControl({ param, value, onChange, ctx }) {
  const editor = EDITORS[param.name];
  return editor ? editor.render(value, onChange, ctx, param) : <Control param={param} value={value} onChange={onChange} />;
}
