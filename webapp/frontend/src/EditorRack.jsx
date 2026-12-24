// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useMemo } from "react";
import { Segmented } from "./controls.jsx";
import Param, { ParamLabel } from "./Param.jsx";
import { useMediaQuery } from "./hooks/useMediaQuery.js";

const GROUP_ORDER = [
  "Engine", "Harmony", "Voicing", "Bass", "Melody",
  "Percussion", "Dynamics", "Render", "More",
];

// Patchbay-style accent per rack module.
const GROUP_ACCENT = {
  Engine: "#46e0d0", Harmony: "#a98cff", Voicing: "#6aa8ff", Bass: "#ffb454",
  Melody: "#5ad17f", Percussion: "#ff6b9d", Dynamics: "#46c8e0",
  Render: "#9aa4b8", More: "#9aa4b8",
};

/** The Editor tab: every parameter, in one rack panel per group. On phones
 *  only the picked group's panel shows, with a module picker to switch.
 *
 *  `view` = { collapsed: {group: bool}, module } is kept by the caller, so it
 *  survives switching tabs. While a song is loaded (`isSong`), the parameters
 *  that don't apply to songs are greyed out and can't be changed. In a groove,
 *  `idle` = {name: why} greys out the ones that can't change the last take; they
 *  can still be changed. `ctx` carries what the special editors need:
 *  { vocab, preview, strike, strikeError, buildFirst }. */
export default function EditorRack({ params, spec, isSong, idle, setField, view, onViewChange, ctx }) {
  const isPhone = useMediaQuery("(max-width: 640px)");
  const grouped = useMemo(() => {
    const by = {};
    for (const p of params) (by[p.group] ||= []).push(p);
    return GROUP_ORDER.filter((g) => by[g]).map((g) => [g, by[g]]);
  }, [params]);

  const toggle = (group) =>
    onViewChange((v) => ({ ...v, collapsed: { ...v.collapsed, [group]: !v.collapsed[group] } }));
  const pick = (group) => onViewChange((v) => ({ ...v, module: group }));

  return (
    <>
      {isSong && (
        <p className="rack-note">
          A song is loaded. It has its own chords and section lengths, so the greyed-out
          controls don't apply. Press + New to start a groove, where they all do.
        </p>
      )}
      <main className="modules">
        {grouped.filter(([group]) => !isPhone || group === view.module).map(([group, ps]) => (
          <Panel key={group} group={group} accent={GROUP_ACCENT[group] || "#9aa4b8"}
            collapsed={!!view.collapsed[group]} onToggle={() => toggle(group)}>
            {ps.map((p) => (
              <React.Fragment key={p.name}>
                {p.name === "swing" && <FeelRow feels={ctx.vocab.feels} spec={spec} setField={setField} />}
                <Param param={p} value={spec[p.name]} onChange={setField(p.name)}
                  off={isSong && !p.applies_to_songs} idle={idle[p.name]} ctx={ctx} />
              </React.Fragment>
            ))}
          </Panel>
        ))}
      </main>

      {isPhone && (
        <div className="module-picker">
          <div className="module-picker-handle" />
          <div className="module-picker-grid">
            {grouped.map(([group]) => (
              <button
                key={group}
                className={`module-picker-btn ${view.module === group ? "active" : ""}`}
                onClick={() => pick(group)}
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

const FEEL = {
  name: "feel",
  help: "Sets swing, the ghost rate, the pocket and whether the bass locks to the kick to "
    + "one feel's values. The feel they match is lit; turn one and it goes out.",
};
// Two values of a control are the same: both empty, or equal (numbers to a hair).
const same = (a, b) => {
  if ((a ?? "") === "" || (b ?? "") === "") return (a ?? "") === (b ?? "");
  if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) < 1e-9;
  return String(a) === String(b);
};

/** The feels (tight, laidback, swing, funk), each the values of the controls it sets,
 *  from the engine (/api/vocab). Pressing one sets them; nothing else is kept. */
function FeelRow({ feels, spec, setField }) {
  const names = Object.keys(feels);
  const lit = names.find((name) => Object.entries(feels[name]).every(([k, v]) => same(spec[k], v)));
  const press = (name) => {
    for (const [control, value] of Object.entries(feels[name])) setField(control)(value);
  };
  return (
    <div className="param">
      <ParamLabel param={FEEL} />
      <fieldset className="param-field param-control">
        <Segmented value={lit} options={names} onChange={press} label="feel" />
      </fieldset>
    </div>
  );
}

function Panel({ group, accent, collapsed, onToggle, children }) {
  return (
    <section className="panel" style={{ "--accent": accent }}>
      <div className="panel-head" onClick={onToggle}>
        <span className="panel-led" />
        <span className="panel-name">{group}</span>
        <span className="panel-chevron">{collapsed ? "▸" : "▾"}</span>
      </div>
      {!collapsed && <div className="panel-body">{children}</div>}
    </section>
  );
}
