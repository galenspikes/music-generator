// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";
import { useStoredState } from "./hooks/useStoredState.js";

const clock = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
const OPENS_IN = { groove: "Open it on the rack", song: "Open it in the Song tab" };

/** The demos under the player: one press plays one, a second stops it. It folds
 *  away to its head line, and stays folded in this browser.
 *
 *  `current` is the demo the patch is, `playing` whether the player is, and
 *  `pending` the demo pressed and still on its way. */
export default function DemoShelf({ demos, current, playing, pending, onPlay, onStop, onOpen, onHome }) {
  const [shown, setShown] = useStoredState("mg_demos", "open");
  const open = shown !== "folded";
  if (demos.length === 0) return null;
  return (
    <section className="shelf" aria-label="Demos">
      <div className="shelf-head">
        <button className="shelf-fold" aria-expanded={open} onClick={() => setShown(open ? "folded" : "open")}>
          <span className="shelf-caret">{open ? "▾" : "▸"}</span>Demos
          <span className="shelf-count">{demos.length}</span>
        </button>
        {open && (
          <p className="shelf-hint">
            Press a demo to hear it, or <button className="shelf-home" onClick={onHome}>⌂ Home</button> for
            one chord, held.
          </p>
        )}
      </div>
      {open && (
        <div className="shelf-pads">
          {demos.map((d, i) => {
            const on = playing && current === d.name;
            const state = on ? " on" : pending === d.name ? " loading" : "";
            return (
              <div className={"pad" + state} key={d.name}>
                <button className="pad-play" aria-pressed={on}
                  title={on ? "Stop" : `${d.title}: ${d.description}`}
                  onClick={() => (on ? onStop() : onPlay(d))}>
                  <span className="pad-num"><span className="pad-lamp" />{String(i + 1).padStart(2, "0")}</span>
                  <b className="pad-title">{d.title}</b>
                  <span className="pad-line">{d.description}</span>
                  <span className="pad-meta">{d.kind} · {clock(d.seconds)}</span>
                </button>
                <button className="pad-open" title={OPENS_IN[d.kind]}
                  aria-label={`${OPENS_IN[d.kind]}: ${d.title}`} onClick={() => onOpen(d)}>open ›</button>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
