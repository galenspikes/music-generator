// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useLayoutEffect, useRef } from "react";

/** The global keyboard shortcuts: Esc closes overlays, ⌘/Ctrl+Enter plays or
 *  stops, ⌘/Ctrl+S downloads the MIDI, ? toggles the help. Deliberately does
 *  NOT hijack the browser's ⌘/Ctrl+R (reload): Reset stays a button. Ignored
 *  while typing in a field, except Escape.
 *
 *  `actions` = { onEscape, onTogglePlay, onDownload, onToggleHelp }; the
 *  latest ones are always used, so they may close over current state. */
export function useKeyboardShortcuts(actions) {
  const latest = useRef(actions);
  useLayoutEffect(() => { latest.current = actions; });

  useEffect(() => {
    const onKey = (e) => {
      const a = latest.current;
      const t = e.target;
      const typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" ||
        t.tagName === "SELECT" || t.isContentEditable);
      if (e.key === "Escape") { a.onEscape(); return; }
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key === "Enter") { e.preventDefault(); a.onTogglePlay(); return; }
      if (mod && (e.key === "s" || e.key === "S")) { e.preventDefault(); a.onDownload(); return; }
      if (!typing && e.key === "?") { e.preventDefault(); a.onToggleHelp(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
}
