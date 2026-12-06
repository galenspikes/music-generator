// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";

export default function Footer({ paramCount }) {
  return (
    <footer className="footer">
      <div className="credit">
        Music Generator — © 2026 <strong>Galen Spikes</strong> · MIT licensed ·{" "}
        <a href="https://galenspikes.github.io/music-generator/" target="_blank" rel="noreferrer">home</a> ·{" "}
        <a href="https://galenspikes.github.io/music-generator/chords.html" target="_blank" rel="noreferrer">chords</a> ·{" "}
        <a href="https://galenspikes.github.io/music-generator/chordbuilder/" target="_blank" rel="noreferrer">chord builder</a> ·{" "}
        <a href="https://galenspikes.github.io/music-generator/docs/" target="_blank" rel="noreferrer">docs</a> ·{" "}
        <a href="https://github.com/galenspikes/music-generator" target="_blank" rel="noreferrer">github</a>
      </div>
      <div className="credit-sub">
        in-process seam · {paramCount} parameters · browser-MIDI preview
      </div>
    </footer>
  );
}
