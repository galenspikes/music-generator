// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useRef, useState } from "react";
import "@shared/sound/song-player.js";
import { postJson } from "@shared/backend.js";
import { midiObjectUrl } from "../util.js";

/** Audition an instrument: one short, undecorated snippet, a literal Cmaj7 via
 *  the engine's `vamp` shorthand (frozen voicing, no drums, no interrupters),
 *  so the timbre is all you hear. Plays through a player of its own, leaving
 *  the main player's take alone. */
export function useInstrumentPreview() {
  const [previewing, setPreviewing] = useState(false);
  const playerRef = useRef(null);

  async function preview(instrument) {
    if (!instrument || previewing) return;
    setPreviewing(true);
    try {
      const data = await postJson("/api/generate", {
        spec: { vamp: "C::maj7", chord_len: "h", seconds: 1.5, bpm: 120, seed: 1, instrument },
      });
      if (!playerRef.current) {
        playerRef.current = document.createElement("song-player");
        playerRef.current.hidden = true;
        document.body.append(playerRef.current);
      }
      playerRef.current.src = midiObjectUrl(data.midi);
      playerRef.current.startWhenReady();
    } catch (_) {
      // best-effort: a failed preview shouldn't disturb the editor
    } finally {
      setPreviewing(false);
    }
  }

  return { previewing, preview };
}
