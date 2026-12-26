// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useEffect, useState } from "react";
import "@shared/sound/song-player.js";
import { count } from "@shared/visits.js";
import DemoShelf from "./DemoShelf.jsx";
import PianoRoll from "./PianoRoll.jsx";
import { downloadAs } from "./util.js";

/** The Listen tab: the player, piano roll and stems, and the demos under them.
 *  Always mounted (hidden on other tabs) because the player lives here: a take
 *  keeps playing while you edit.
 *
 *  `onPlayDemo(demo)` opens a demo and resolves to whether it did; the take then
 *  plays as soon as it's in. */
export default function ListenDeck({ hidden, generation, demos, currentDemo, onPlayDemo, onOpenDemo, onHome }) {
  const { playerRef, envelope, tracks, downloadUrl } = generation;
  const [playing, setPlaying] = useState(false);
  const [pending, setPending] = useState(null); // a demo pressed, not playing yet
  useEffect(() => {
    const player = playerRef.current;
    player.addEventListener("start", () => { count("played"); setPlaying(true); setPending(null); });
    player.addEventListener("stop", () => setPlaying(false));
  }, [playerRef]);
  useEffect(() => { if (generation.status === "error") setPending(null); }, [generation.status]);
  const playDemo = async (demo) => {
    playerRef.current.stop(); // what was playing stops now, not when the new take is in
    setPending(demo.name);
    if (!(await onPlayDemo(demo))) setPending((p) => (p === demo.name ? null : p));
  };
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
      <DemoShelf demos={demos} current={currentDemo} playing={playing} pending={pending}
        onPlay={playDemo} onStop={() => playerRef.current.stop()} onOpen={onOpenDemo} onHome={onHome} />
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
