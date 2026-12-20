// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect } from "react";
import { unlock } from "@shared/sound/sound.js";

/** Browsers start a page's audio suspended. Wake it on the first click or key, so
 *  sounds that come a moment later (an instrument preview) are heard. */
export function useAudioUnlock() {
  useEffect(() => {
    const events = ["pointerdown", "keydown"];
    events.forEach((name) => window.addEventListener(name, unlock, { capture: true }));
    return () => events.forEach((name) => window.removeEventListener(name, unlock, { capture: true }));
  }, []);
}
