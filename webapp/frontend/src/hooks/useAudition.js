// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useRef, useState } from "react";
import "@shared/sound/song-player.js";
import { onFont } from "@shared/sound/sound.js";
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
 *  the main player's take alone. The last one asked for is the one that plays.
 *  That player is hidden, so `error` says why one didn't: the engine's error, or
 *  sounds that didn't load (the next one tries them again). */
export function useAudition() {
  const [error, setError] = useState("");
  const playerRef = useRef(null);
  const latest = useRef(0);
  const font = useRef({});
  const waiting = useRef(false); // asked to play and not started yet

  useEffect(() => onFont((status) => {
    font.current = status;
    if (status.state === "failed" && waiting.current) {
      waiting.current = false;
      setError("The sounds didn't load. Check your connection and try again.");
    }
  }), []);

  function player() {
    if (!playerRef.current) {
      const el = document.createElement("song-player");
      el.hidden = true;
      el.addEventListener("start", () => { waiting.current = false; });
      el.addEventListener("error", () => {
        waiting.current = false;
        setError("That didn't play. Try again.");
      });
      document.body.append(el);
      playerRef.current = el;
    }
    return playerRef.current;
  }

  async function play(spec) {
    const asked = ++latest.current;
    setError("");
    try {
      const data = await postJson("/api/generate", { spec });
      if (asked !== latest.current) return;
      const el = player();
      el.src = midiObjectUrl(data.midi);
      waiting.current = true;
      el.startWhenReady();
      if (font.current.state === "failed") el.start(); // asks for the sounds again
    } catch (e) {
      if (asked === latest.current) setError(`That didn't play: ${e.message}`);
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
