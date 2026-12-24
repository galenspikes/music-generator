// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";
import { Control } from "./controls.jsx";
import HarmonyEditor from "./HarmonyEditor.jsx";
import { InstrumentPicker, VoiceInstrumentPicker } from "./InstrumentPicker.jsx";
import { GrooveMulti, GrooveSelect, PercField, PercList } from "./PercEditor.jsx";
import { pretty } from "./util.js";

// Parameters with an editor of their own instead of the generic control.
// `render(value, onChange, ctx)`; `boxed` ones sit in a .param-control box at
// normal width, the rest span the panel.
const EDITORS = {
  keys: {
    render: (v, oc, { strike, strikeError, buildFirst }) =>
      <HarmonyEditor value={v} onChange={oc} strike={strike} strikeError={strikeError} buildFirst={buildFirst} />,
  },
  perc_main: { render: (v, oc, { vocab }) => <PercField value={v} kind="drums" onChange={oc} vocab={vocab} /> },
  perc_interrupters: { render: (v, oc, { vocab }) => <PercList value={v} kind="drums" onChange={oc} vocab={vocab} /> },
  chord_interrupters: { render: (v, oc, { vocab }) => <PercList value={v} kind="chord" onChange={oc} vocab={vocab} /> },
  // Preset grooves: discoverable dropdowns/chips instead of blank text fields.
  perc_main_key: { boxed: true, render: (v, oc, { vocab }) => <GrooveSelect value={v} grooves={vocab.grooves} onChange={oc} /> },
  perc_intr_keys: { render: (v, oc, { vocab }) => <GrooveMulti value={v} grooves={vocab.grooves} onChange={oc} /> },
  instrument: {
    render: (v, oc, { vocab, preview }) => (
      <InstrumentPicker value={v} instruments={vocab.instruments} catalog={vocab.instrumentCatalog}
        onChange={oc} onPreview={preview.preview} previewing={preview.previewing} />
    ),
  },
  voice_instrument: {
    render: (v, oc, { vocab, preview }) => (
      <VoiceInstrumentPicker value={v} instruments={vocab.instruments}
        onChange={oc} onPreview={preview.preview} />
    ),
  },
};

/** One parameter in a rack panel: its label (with the help tooltip) and its
 *  control. `off` greys it out and locks it: a song decides it. `idle`, the
 *  engine's reason it can't change this take ("does nothing while ..."), greys
 *  it out and says why on hover; it can still be changed. `ctx` =
 *  { vocab, preview, strike, strikeError, buildFirst } for the special editors. */
export default function Param({ param, value, onChange, off = false, idle, ctx }) {
  const editor = EDITORS[param.name];
  const why = !off && idle ? `${idle[0].toUpperCase()}${idle.slice(1)}.` : undefined;
  const state = (off ? " off" : "") + (why ? " idle" : "");
  if (editor && !editor.boxed) {
    return (
      <div className={"param wide" + state} title={why}>
        <ParamLabel param={param} />
        <fieldset className="param-field" disabled={off}>{editor.render(value, onChange, ctx)}</fieldset>
      </div>
    );
  }
  const wide = !editor && (["text", "taglist", "chips"].includes(param.control) || param.multiline);
  return (
    <div className={"param" + (wide ? " wide" : "") + state} title={why}>
      <ParamLabel param={param} />
      <fieldset className="param-field param-control" disabled={off}>
        {editor ? editor.render(value, onChange, ctx) : <Control param={param} value={value} onChange={onChange} />}
      </fieldset>
    </div>
  );
}

export function ParamLabel({ param }) {
  return (
    <div className="param-label">
      <span>{pretty(param.name)}</span>
      {param.help && <span className="info" data-tip={param.help} tabIndex={0} role="button" aria-label={param.help}>?</span>}
    </div>
  );
}
