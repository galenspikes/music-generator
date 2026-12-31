// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";
import { Knob } from "./controls.jsx";

// The mix: a strip for each part, with its volume, pan, reverb and chorus. The parts,
// the sends and where each part starts come from the engine (/api/vocab's `mix`).

export const SEND_LABEL = { vol: "volume", pan: "pan", reverb: "reverb", chorus: "chorus" };
const title = (name) => name[0].toUpperCase() + name.slice(1);
const panLabel = (v) => (v === 64 ? "C" : String(v));

/** Python's round(), a half to the even neighbour, so a pan worked out here is the engine's. */
const roundEven = (x) => {
  const r = Math.round(x);
  return Math.abs(x % 1) === 0.5 && r % 2 ? r - 1 : r;
};

/** Where each part starts with Width at `panSpread`, as the engine's midiout.starting_mix. */
export function startingMix(mixVocab, panSpread) {
  const spread = Math.min(1, Math.max(0, Number(panSpread) || 0));
  return Object.fromEntries(mixVocab.parts.map((part) => {
    const pan = roundEven(64 + (mixVocab.pan_positions[part] || 0) * spread * 63);
    return [part, { ...mixVocab.start[part], pan: Math.min(127, Math.max(0, pan)) }];
  }));
}

/** The rack's entries (`drums.vol=66`) as {part: {send: value}}, and back. */
export function parseMix(entries) {
  const mix = {};
  for (const entry of entries || []) {
    const [place, value] = String(entry).split("=");
    const [part, send] = (place || "").trim().toLowerCase().split(".");
    if (part && send && value !== undefined && value.trim() !== "") {
      mix[part] = { ...mix[part], [send]: Number(value) };
    }
  }
  return mix;
}
export const mixEntries = (mix) =>
  Object.entries(mix).flatMap(([part, sends]) =>
    Object.entries(sends).map(([send, value]) => `${part}.${send}=${value}`));

/** The Editor's mixer. A knob left alone sends nothing: it shows in grey where its
 *  part starts (Width moves the voices' pans). Turned, it's set; double-clicked, or
 *  with its strip's ×, it's left alone again. `idle` = {"mix.<part>": why} greys out
 *  a part that can't sound in this take, and says why. */
export function Mixer({ value, onChange, mixVocab, panSpread, idle }) {
  const mix = parseMix(value);
  const start = startingMix(mixVocab, panSpread);
  const put = (part, sends) => {
    const next = { ...mix, [part]: sends };
    if (!Object.keys(sends).length) delete next[part];
    onChange(mixEntries(next));
  };
  const clear = (part, send) => {
    const { [send]: _gone, ...rest } = mix[part] || {};
    put(part, rest);
  };
  return (
    <div className="mixer">
      {mixVocab.parts.map((part) => {
        const own = mix[part] || {};
        const why = idle[`mix.${part}`];
        return (
          <div className={"mixer-strip" + (why ? " idle" : "")} key={part} data-part={part}
            title={why ? `${title(why)}.` : undefined}>
            <div className="mixer-head">
              <span>{title(part)}</span>
              {Object.keys(own).length > 0 && (
                <button type="button" className="mixer-clear" title={`${title(part)}: back to where it starts`}
                  aria-label={`clear the ${part}'s mix`} onClick={() => put(part, {})}>×</button>
              )}
            </div>
            <div className="mixer-knobs">
              {mixVocab.sends.map((send) => {
                const isSet = send in own;
                return (
                  <div className={"mixer-knob" + (isSet ? "" : " unset")} key={send} data-send={send}
                    onDoubleClick={() => isSet && clear(part, send)}>
                    <Knob value={isSet ? own[send] : start[part][send]} min={0} max={127} step={1}
                      label={`${title(part)} ${SEND_LABEL[send] || send}`} format={send === "pan" ? panLabel : undefined}
                      onChange={(v) => put(part, { ...own, [send]: v })} />
                    <small>{SEND_LABEL[send] || send}</small>
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
