// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useRef, useState } from "react";
import "@shared/sound/song-player.js";
import { postJson } from "@shared/backend.js";
import { midiObjectUrl } from "../util.js";

/** A chord or a few (`keys`, `count` of them), as the patch `spec` voices them:
 *  its instruments, voicing and chord families (a bare root takes its quality
 *  from them), a half note each at 120 bpm. Voiced on their own, where in the
 *  groove a chord is voiced from the one before. */
export const strikeSpec = (spec, keys, count) => ({
  keys, chord_len: "h", seconds: Math.max(1, count), bpm: 120, seed: 1,
  instrument: spec.instrument, voice_instrument: spec.voice_instrument,
  voicing: spec.voicing, chords: spec.chords,
});

/** Short takes to try something by ear, through a player of their own, leaving
 *  the main player's take alone. The last one asked for is the one that plays;
 *  `error` says why it didn't. */
export function useAudition() {
  const [error, setError] = useState("");
  const playerRef = useRef(null);
  const latest = useRef(0);

  async function play(spec) {
    const asked = ++latest.current;
    setError("");
    try {
      const data = await postJson("/api/generate", { spec });
      if (asked !== latest.current) return;
      if (!playerRef.current) {
        playerRef.current = document.createElement("song-player");
        playerRef.current.hidden = true;
        document.body.append(playerRef.current);
      }
      playerRef.current.src = midiObjectUrl(data.midi);
      playerRef.current.startWhenReady();
    } catch (e) {
      if (asked === latest.current) setError(e.message);
    }
  }

  return { play, error };
}

/** Audition an instrument: one short, undecorated snippet, a literal Cmaj7 via
 *  the engine's `vamp` shorthand (frozen voicing, no drums, no interrupters),
 *  so the timbre is all you hear. */
export function useInstrumentPreview() {
  const audition = useAudition();
  const [previewing, setPreviewing] = useState(false);

  async function preview(instrument) {
    if (!instrument || previewing) return;
    setPreviewing(true);
    // Best-effort: a failed preview shouldn't disturb the editor.
    await audition.play({ vamp: "C::maj7", chord_len: "h", seconds: 1.5, bpm: 120, seed: 1, instrument });
    setPreviewing(false);
  }

  return { previewing, preview };
}
