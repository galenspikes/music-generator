// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useState } from "react";

const SEEN = "mg_seen_welcome";

/** The first-visit welcome: stays up until it's closed, then never shows
 *  again in this browser. */
export function useWelcome() {
  const [show, setShow] = useState(
    () => typeof localStorage !== "undefined" && !localStorage.getItem(SEEN));
  const dismiss = () => {
    setShow(false);
    try { localStorage.setItem(SEEN, "1"); } catch (_) { /* private mode */ }
  };
  return { show, dismiss };
}
