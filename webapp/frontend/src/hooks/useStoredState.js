// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useState } from "react";

const storage = () => (typeof localStorage !== "undefined" ? localStorage : null);

/** useState that is remembered in this browser (localStorage) under `key`. */
export function useStoredState(key, initial) {
  const [value, setValue] = useState(() => storage()?.getItem(key) || initial);
  useEffect(() => {
    try { storage()?.setItem(key, value); } catch (_) { /* private mode */ }
  }, [key, value]);
  return [value, setValue];
}
