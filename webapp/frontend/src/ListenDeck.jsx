// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useEffect } from "react";
import "@shared/sound/song-player.js";
import { count } from "@shared/visits.js";
import PianoRoll from "./PianoRoll.jsx";
import { downloadAs } from "./util.js";

// One-click charts under the player.
const QUICK_CHARTS = [
  { label: "ii–V–I", keys: "C::maj7, A::min9, D::min7, G::13" },
  { label: "Quartal drift", keys: "D::quartal, E::quartal, G::quartal, A::quartal" },
  { label: "Slash / pedal", keys: "G::maj/C, F::7/Eb, C:1:maj/G, Am::min7" },
  { label: "Chart *N", keys: "[C::maj7, A::min7]*2, G:1:sus2add6*2" },
];

/** The Listen tab: the player, piano roll and stems. Always mounted (hidden on
 *  other tabs) because the player lives here: a take keeps playing while you edit. */
export default function ListenDeck({ hidden, generation, isSong, onChart }) {
  const { playerRef, envelope, tracks, downloadUrl } = generation;
  useEffect(() => {
    playerRef.current.addEventListener("start", () => count("played"));
  }, [playerRef]);
  const downloadAudio = async () => {
    const url = URL.createObjectURL(await playerRef.current.wav());
    downloadAs(url, "capricorn.wav");
    URL.revokeObjectURL(url);
    count("downloaded");
  };
  return (
    <section className={"deck" + (hidden ? " tab-hidden" : "")}>
      <div className="player-wrap">
        <song-player ref={playerRef} />
        <Waveform envelope={envelope} />
        <PianoRoll playerRef={playerRef} />
        <div className="deck-foot">
          <div className="stems">
            {tracks.map((t) => (
              <span className="stem" key={t.index}>{t.name}<b>{t.notes}</b></span>
            ))}
          </div>
          {downloadUrl && (
            <div className="downloads">
              <button className="dl" title="What you hear here, as an audio file"
                onClick={downloadAudio}>⤓ WAV</button>
              <a className="dl" href={downloadUrl} download="capricorn.mid"
                title="The notes and the mix. Whatever opens it plays it with its own sounds."
                onClick={() => count("downloaded")}>⤓ MIDI</a>
            </div>
          )}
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
