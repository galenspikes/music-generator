// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";
import { TELL_ME_URL, WHAT_IS_COUNTED } from "@shared/visits.js";

export default function Footer({ paramCount }) {
  return (
    <footer className="footer">
      <div className="credit">
        Capricorn — © 2026 <strong>Galen Spikes</strong> · MIT licensed ·{" "}
        <a href="https://galenspikes.github.io/music-generator/" target="_blank" rel="noreferrer">home</a> ·{" "}
        <a href="https://galenspikes.github.io/music-generator/chords.html" target="_blank" rel="noreferrer">chords</a> ·{" "}
        <a href="https://galenspikes.github.io/music-generator/chordbuilder/" target="_blank" rel="noreferrer">chord builder</a> ·{" "}
        <a href="https://galenspikes.github.io/music-generator/docs/" target="_blank" rel="noreferrer">docs</a> ·{" "}
        <a href="https://github.com/galenspikes/music-generator" target="_blank" rel="noreferrer">github</a> ·{" "}
        <a href={TELL_ME_URL} target="_blank" rel="noreferrer">tell me what you made</a>
      </div>
      <div className="credit-sub">
        in-process seam · {paramCount} parameters · sounds:{" "}
        <a href="sound/LICENSE.MuseScore_General.md" target="_blank" rel="noreferrer">MuseScore General</a>, played by{" "}
        <a href="sound/LICENSE.fluidsynth.txt" target="_blank" rel="noreferrer">FluidSynth</a>
      </div>
      <div className="counted">{WHAT_IS_COUNTED}</div>
    </footer>
  );
}
