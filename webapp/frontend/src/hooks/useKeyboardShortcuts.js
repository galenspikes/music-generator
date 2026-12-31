// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useLayoutEffect, useRef } from "react";

/** The global keyboard shortcuts: Esc closes overlays, Space or ⌘/Ctrl+Enter plays
 *  or stops, ⌘/Ctrl+S downloads the MIDI, ? toggles the help. Deliberately does
 *  NOT hijack the browser's ⌘/Ctrl+R (reload): Home stays a button. Ignored
 *  while typing in a field, except Escape.
 *
 *  Space is the page's where something else wants it: in a field it's a space; on a
 *  control reached from the keyboard it presses that; and with `spacePlays` false
 *  (reading the docs) it turns the page. A button clicked with the mouse keeps the
 *  focus without wanting Space, so there it plays. (Not `:focus-visible`: Chrome turns
 *  that on for whatever has the focus as soon as a key is pressed.)
 *
 *  `actions` = { onEscape, onTogglePlay, onDownload, onToggleHelp, spacePlays }; the
 *  latest ones are always used, so they may close over current state. */
export function useKeyboardShortcuts(actions) {
  const latest = useRef(actions);
  useLayoutEffect(() => { latest.current = actions; });

  useEffect(() => {
    // How what has the focus got it: by a press on it, or from the keyboard.
    let pressed = null, byPointer = false;
    const onPointer = (e) => { pressed = e.target; };
    const onFocus = (e) => { byPointer = pressed instanceof Node && e.target.contains(pressed); pressed = null; };
    const onKey = (e) => {
      const a = latest.current;
      const t = e.target;
      const typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" ||
        t.tagName === "SELECT" || t.isContentEditable);
      if (e.key === "Escape") { a.onEscape(); return; }
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key === "Enter") { e.preventDefault(); a.onTogglePlay(); return; }
      const free = !t || t === document.body || t === document.documentElement || byPointer;
      if (e.key === " " && !mod && !e.altKey && !typing && a.spacePlays && free) {
        e.preventDefault();
        if (!e.repeat) a.onTogglePlay();
        return;
      }
      if (mod && (e.key === "s" || e.key === "S")) { e.preventDefault(); a.onDownload(); return; }
      if (!typing && e.key === "?") { e.preventDefault(); a.onToggleHelp(); }
    };
    window.addEventListener("pointerdown", onPointer, true);
    window.addEventListener("focusin", onFocus, true);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("pointerdown", onPointer, true);
      window.removeEventListener("focusin", onFocus, true);
      window.removeEventListener("keydown", onKey);
    };
  }, []);
}
