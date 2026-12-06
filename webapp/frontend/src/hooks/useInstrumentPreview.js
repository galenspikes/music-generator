// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useRef, useState } from "react";
import { postJson } from "../backend.js";
import { midiObjectUrl } from "../util.js";

/** Audition an instrument: one short, undecorated snippet, a literal Cmaj7 via
 *  the engine's `vamp` shorthand (frozen voicing, no drums, no interrupters),
 *  so the timbre is all you hear. Plays through its own hidden player
 *  (`playerRef`), leaving the main player's take alone. */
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
      const player = playerRef.current;
      if (!player) return;
      try { player.stop(); } catch (_) { /* not playing */ }
      const onLoad = () => {
        player.removeEventListener("load", onLoad);
        try { player.start(); } catch (_) { /* not ready */ }
      };
      player.addEventListener("load", onLoad);
      player.src = midiObjectUrl(data.midi);
    } catch (_) {
      // best-effort: a failed preview shouldn't disturb the editor
    } finally {
      setPreviewing(false);
    }
  }

  return { previewing, preview, playerRef };
}
