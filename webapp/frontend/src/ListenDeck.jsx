// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useEffect } from "react";
import { count } from "@shared/visits.js";

// One-click charts under the player.
const QUICK_CHARTS = [
  { label: "ii–V–I", keys: "C::maj7, A::min9, D::min7, G::13" },
  { label: "Quartal drift", keys: "D::quartal, E::quartal, G::quartal, A::quartal" },
  { label: "Slash / pedal", keys: "G::maj/C, F::7/Eb, C:1:maj/G, Am::min7" },
  { label: "Chart *N", keys: "[C::maj7, A::min7]*2, G:1:sus2add6*2" },
];

/** The Listen tab: the player, piano roll and stems. Always mounted (hidden on
 *  other tabs) because the players live here: a take keeps playing while you
 *  edit, and the hidden preview player auditions instruments. */
export default function ListenDeck({ hidden, generation, previewPlayerRef, soundFontUrl, isSong, onChart }) {
  const { playerRef, vizRef, envelope, tracks, downloadUrl } = generation;
  useEffect(() => {
    playerRef.current.addEventListener("start", () => count("played"));
  }, [playerRef]);
  return (
    <section className={"deck" + (hidden ? " tab-hidden" : "")}>
      <div className="player-wrap">
        <midi-player
          ref={playerRef}
          sound-font={soundFontUrl}
          visualizer="#viz"
        />
        <Waveform envelope={envelope} />
        <midi-visualizer ref={vizRef} id="viz" type="piano-roll" />
        <midi-player ref={previewPlayerRef} sound-font={soundFontUrl} style={{ display: "none" }} />
        <div className="deck-foot">
          <div className="stems">
            {tracks.map((t) => (
              <span className="stem" key={t.index}>{t.name}<b>{t.notes}</b></span>
            ))}
          </div>
          {downloadUrl && <a className="dl" href={downloadUrl} download="capricorn.mid"
            onClick={() => count("downloaded")}>⤓ MIDI</a>}
        </div>
      </div>
      <div className="presets">
        {QUICK_CHARTS.map((c) => (
          <button key={c.label} className="preset" disabled={isSong}
            title={isSong ? "A song has its own chords. Press + New to start a groove." : c.keys}
            onClick={() => onChart(c.keys)}>{c.label}</button>
        ))}
      </div>
    </section>
  );
}

/* Time-bucketed note-density envelope from /api/generate: a lightweight
   "waveform" reading (webapp-ui-design.md), not a precise analytical chart.
   One hue, no legend (single series), no gridlines or tooltip, like the
   decorative level meter of a real synth/DAW waveform strip. */
function Waveform({ envelope }) {
  if (!envelope || envelope.length === 0) return null;
  return (
    <div className="waveform" role="img" aria-label="note-density envelope over time">
      {envelope.map((v, i) => (
        <div key={i} className="waveform-bar" style={{ height: `${Math.max(4, v * 100)}%` }} />
      ))}
    </div>
  );
}
