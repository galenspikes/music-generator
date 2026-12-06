// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useState } from "react";
import { listPresets, listSongs } from "../backend.js";

/** What the Library tab lists: songs (built-in and the user's), presets, and
 *  the bundled theory demos. */
export function useLibrary() {
  const [songs, setSongs] = useState([]);
  const [presets, setPresets] = useState([]);
  const [demos, setDemos] = useState([]);
  const replace = (lib) => {
    setSongs(lib.songs || []);
    setPresets(lib.presets || []);
    setDemos(lib.demos || []);
  };
  const refreshSongs = () => listSongs().then(setSongs).catch(() => {});
  const refreshPresets = () => listPresets().then(setPresets).catch(() => {});
  return { songs, presets, demos, replace, refreshSongs, refreshPresets };
}
