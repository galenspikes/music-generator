// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useMemo } from "react";
import { Segmented, Toggle } from "./controls.jsx";
import { Cell, helpFor, ParamControl } from "./Param.jsx";
import { Mixer } from "./Mixer.jsx";
import { FillsControl, PatternControl } from "./PercEditor.jsx";
import { useMediaQuery } from "./hooks/useMediaQuery.js";

// The modules, in the order a phone's module picker and the controls reference page
// list them (tools/instrument_reference.py; a test keeps the two the same).
const GROUP_ORDER = ["Chords", "Drums", "Voices", "Bass", "Lead", "Feel", "Time", "Mix"];

// The Editor: what you write sits on top, side by side (the score), and every knob is
// in one strip below. Each module is rows of controls, each a setting's name, or one of
// the controls below that stand for a few. Every setting on the rack is placed once:
// here, on a module's head (HEAD) or on the top bar (TOP_BAR). A browser test checks.
const SCORE = [
  ["Chords", [["keys"], ["chord_len", "velocity_mode_chords", "random_roots", "full_progression"],
    ["chords", "chords_order"], ["chord_interrupters", "chord_fill_rate"]]],
  ["Drums", [["pattern"], ["fills"]]],
];
const STRIP = [
  ["Voices", [["instrument"], ["voice_instrument"], ["satb_style", "voicing"],
    ["counterpoint_step", "counterpoint_suspension_prob", "counterpoint_anticipation_prob"]]],
  ["Bass", [["bass_style"], ["bass_step"], ["bass_lock_kick"]]],
  ["Drums", [["perc_fill_rate", "perc_fill_curve", "perc_ghost_rate"], ["perc_ghost_note", "velocity_mode_drums"],
    ["perc_pocket"]]],
  ["Feel", [["feel"], ["swing"]]],
  ["Time", [["seconds", "seed"]]],
  ["Lead", [["lead_instrument"], ["lead_motif"], ["lead_density", "lead_rests"], ["lead_register"]]],
  // A row of its own, the width of the strip, under the rest.
  ["Mix", [["mix", "pan_spread", "split_stems"]]],
];
// The switches on a module's head: the drums' is lit for drums (off is no_perc), the
// lead's for a lead. A module whose switch is off is greyed out.
const HEAD = {
  Drums: { name: "no_perc", label: "drums", on: "Drums are on", off: "Drums are off", inverted: true },
  Lead: { name: "lead", label: "lead", on: "The lead is on", off: "The lead is off" },
};
const isOn = (switch_, spec) => (switch_.inverted ? !spec[switch_.name] : !!spec[switch_.name]);
export const TOP_BAR = ["bpm"];

// Controls that stand for a few settings, and the ones that span their module.
const COMBINED = {
  pattern: {
    names: ["perc_main", "perc_main_key", "perc_stages"], label: "Pattern",
    help: "Where the drums come from: a pattern you write or draw on the grid, a groove from the "
      + "percussion library, or stages that change as the piece goes. The lit one plays; stages win "
      + "over a library groove, which wins over the pattern.\n\nIn a song file: perc.main, "
      + "perc.main_key, perc.stages · Command line: --perc-main, --perc-main-key, --perc-stages",
  },
  fills: {
    names: ["perc_interrupters", "perc_intr_keys"], label: "Fills",
    help: "Motifs that now and then take the pattern's place: your own, and the fills of library "
      + "grooves. How often is the fill rate.\n\nIn a song file: perc.interrupters, "
      + "perc.interrupter_keys · Command line: --perc-interrupters, --perc-intr-keys",
  },
};
const FEEL = {
  label: "Feel",
  help: "Sets swing, ghosts, the pocket and whether the bass locks to the kick to one feel's "
    + "values. The feel they match is lit; turn one and it goes out.\n\nIn a song file: feel",
};
const WIDE = new Set(["keys", "pattern", "fills", "instrument", "voice_instrument", "chords",
  "chord_interrupters", "bass_style", "perc_pocket", "lead_instrument", "lead_motif", "mix"]);

/** The Editor tab: every setting, in modules. On phones one module shows at a time, with
 *  a module picker to switch.
 *
 *  `view` = { module } is kept by the caller, so it survives switching tabs. While a song
 *  is loaded (`isSong`), the settings that don't apply to songs are greyed out and can't
 *  be changed. In a groove, `idle` = {name: why} greys out the ones that can't change the
 *  last take; they can still be changed. `ctx` carries what the special editors need:
 *  { vocab, preview, strike, strikeError, buildFirst }, and the `spec`. */
export default function EditorRack({ params, spec, isSong, idle, setField, view, onViewChange, ctx }) {
  const isPhone = useMediaQuery("(max-width: 640px)");
  const byName = useMemo(() => Object.fromEntries(params.map((p) => [p.name, p])), [params]);

  const cell = (name) => {
    if (name === "feel") {
      return (
        <Cell key={name} name="feel" label={FEEL.label} help={FEEL.help}>
          <FeelButtons feels={ctx.vocab.feels} spec={spec} setField={setField} />
        </Cell>
      );
    }
    const combined = COMBINED[name];
    const names = combined ? combined.names : [name];
    const ps = names.map((n) => byName[n]).filter(Boolean);
    if (!ps.length) return null;
    const off = isSong && ps.every((p) => !p.applies_to_songs);
    const why = names.map((n) => idle[n]).filter(Boolean);
    const props = {
      key: name, name: names[0], wide: WIDE.has(name), off,
      idle: why.length === names.length ? why[0] : undefined,
      label: combined ? combined.label : ps[0].label, help: combined ? combined.help : helpFor(ps[0]),
    };
    if (name === "pattern") return <Cell {...props}><PatternControl spec={spec} setField={setField} vocab={ctx.vocab} /></Cell>;
    if (name === "fills") return <Cell {...props}><FillsControl spec={spec} setField={setField} vocab={ctx.vocab} /></Cell>;
    if (name === "mix") {
      return (
        <Cell {...props}>
          <Mixer value={spec.mix} onChange={setField("mix")} mixVocab={ctx.vocab.mix}
            panSpread={spec.pan_spread} idle={idle} />
        </Cell>
      );
    }
    return (
      <Cell {...props}>
        <ParamControl param={ps[0]} value={spec[name]} onChange={setField(name)} ctx={{ ...ctx, spec }} />
      </Cell>
    );
  };

  // A module's switch. A song decides one that doesn't apply to songs; the engine's
  // reason one can't change this take shows on hover, as a control's does.
  const head = (group) => {
    const switch_ = HEAD[group];
    const param = switch_ && byName[switch_.name];
    if (!param) return null;
    const on = isOn(switch_, spec);
    const locked = isSong && !param.applies_to_songs;
    const why = idle[switch_.name];
    const title = locked ? "A song sets its own"
      : why ? `${why[0].toUpperCase()}${why.slice(1)}.` : on ? switch_.on : switch_.off;
    return (
      <span className={"module-switch" + (why && !locked ? " idle" : "")} data-param={switch_.name} title={title}>
        <fieldset disabled={locked}>
          <Toggle value={on} onChange={(next) => setField(switch_.name)(switch_.inverted ? !next : next)}
            label={switch_.label} />
        </fieldset>
      </span>
    );
  };
  const inScore = (group) => SCORE.some(([g]) => g === group);

  // A module in the score and the strip has its switch on the score's.
  const module = (group, rows, { where }) => (
    <Module key={`${where}-${group}`} group={group} where={where}
      head={where === "strip" && inScore(group) ? null : head(group)}
      off={HEAD[group] ? !isOn(HEAD[group], spec) || (isSong && !byName[HEAD[group].name]?.applies_to_songs) : false}>
      {rows.map((row, i) => <div className="module-row" key={i}>{row.map(cell)}</div>)}
    </Module>
  );

  // A phone shows one module at a time: its rows from the score and the strip together.
  const phoneModule = () => {
    const group = GROUP_ORDER.includes(view.module) ? view.module : GROUP_ORDER[0];
    const rows = [...SCORE, ...STRIP].filter(([g]) => g === group).flatMap(([, r]) => r);
    return module(group, rows, { where: "phone" });
  };

  return (
    <>
      {isSong && (
        <p className="rack-note">
          A song is loaded. It has its own chords and section lengths, so the greyed-out
          controls don't apply. Press + New to start a groove, where they all do.
        </p>
      )}
      {isPhone ? (
        <main className="modules phone">{phoneModule()}</main>
      ) : (
        <main className="modules">
          <section className="score">{SCORE.map(([g, rows]) => module(g, rows, { where: "score" }))}</section>
          <section className="strip">{STRIP.map(([g, rows]) => module(g, rows, { where: "strip" }))}</section>
        </main>
      )}

      {isPhone && (
        <div className="module-picker">
          <div className="module-picker-handle" />
          <div className="module-picker-grid">
            {GROUP_ORDER.map((group) => (
              <button
                key={group}
                className={`module-picker-btn ${view.module === group ? "active" : ""}`}
                onClick={() => onViewChange((v) => ({ ...v, module: group }))}
              >
                {group}
              </button>
            ))}
          </div>
        </div>
      )}
    </>
  );
}

// Two values of a control are the same: both empty, or equal (numbers to a hair).
const same = (a, b) => {
  if ((a ?? "") === "" || (b ?? "") === "") return (a ?? "") === (b ?? "");
  if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) < 1e-9;
  return String(a) === String(b);
};

/** The feels (tight, laidback, swing, funk), each the values of the controls it sets,
 *  from the engine (/api/vocab). Pressing one sets them; nothing else is kept. */
function FeelButtons({ feels, spec, setField }) {
  const names = Object.keys(feels);
  const lit = names.find((name) => Object.entries(feels[name]).every(([k, v]) => same(spec[k], v)));
  const press = (name) => {
    for (const [control, value] of Object.entries(feels[name])) setField(control)(value);
  };
  return <Segmented value={lit} options={names} onChange={press} label="feel" />;
}

// Patchbay-style accent per module.
const ACCENT = {
  Chords: "#a98cff", Drums: "#ff6b9d", Voices: "#6aa8ff", Bass: "#ffb454", Lead: "#9be36b",
  Feel: "#46c8e0", Time: "#46e0d0", Mix: "#9aa4b8",
};

function Module({ group, where, head, off, children }) {
  return (
    <section className={`module in-${where}` + (off ? " off" : "")} style={{ "--accent": ACCENT[group] }}
      aria-label={group}>
      <div className="module-head">
        <span className="module-led" />
        <span className="module-name">{group}</span>
        {head}
      </div>
      <div className="module-body">{children}</div>
    </section>
  );
}
