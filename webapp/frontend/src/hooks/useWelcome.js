// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useState } from "react";

const SEEN = "mg_seen_welcome";

/** The first-visit welcome, remembered per browser. It dismisses itself
 *  after 8 s so it never blocks a returning user who ignores it. */
export function useWelcome() {
  const [show, setShow] = useState(
    () => typeof localStorage !== "undefined" && !localStorage.getItem(SEEN));
  const dismiss = () => {
    setShow(false);
    try { localStorage.setItem(SEEN, "1"); } catch (_) { /* private mode */ }
  };
  useEffect(() => {
    if (!show) return;
    const id = setTimeout(dismiss, 8000);
    return () => clearTimeout(id);
  }, [show]);
  return { show, dismiss };
}
