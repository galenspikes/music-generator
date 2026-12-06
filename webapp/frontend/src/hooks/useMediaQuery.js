// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useState } from "react";

const matches = (query) =>
  typeof window !== "undefined" && !!window.matchMedia && window.matchMedia(query).matches;

/** Whether a CSS media query matches, kept current as the window changes. */
export function useMediaQuery(query) {
  const [value, setValue] = useState(() => matches(query));
  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia(query);
    const update = () => setValue(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, [query]);
  return value;
}
