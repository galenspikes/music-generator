// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useState } from "react";
import { listPresets, listSongs } from "@shared/backend.js";

/** What the Library tab lists: the demos, songs (built-in and the user's) and presets. */
export function useLibrary() {
  const [demos, setDemos] = useState([]);
  const [songs, setSongs] = useState([]);
  const [presets, setPresets] = useState([]);
  const replace = (lib) => {
    setDemos(lib.demos || []);
    setSongs(lib.songs || []);
    setPresets(lib.presets || []);
  };
  const refreshSongs = () => listSongs().then(setSongs).catch(() => {});
  const refreshPresets = () => listPresets().then(setPresets).catch(() => {});
  return { demos, songs, presets, replace, refreshSongs, refreshPresets };
}
