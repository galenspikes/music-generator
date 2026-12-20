// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useState } from "react";
import { DEFAULT_FONT, useFont as playWith } from "@shared/sound/sound.js";
import { getJson } from "../backend.js";
import { useStoredState } from "./useStoredState.js";

// SoundFonts opened from this computer, kept in this browser: name → file.
const store = (mode, work) => new Promise((resolve, reject) => {
  const opening = indexedDB.open("soundfonts", 1);
  opening.onupgradeneeded = () => opening.result.createObjectStore("files");
  opening.onerror = () => reject(opening.error);
  opening.onsuccess = () => {
    const transaction = opening.result.transaction("files", mode);
    const asked = work(transaction.objectStore("files"));
    transaction.oncomplete = () => { opening.result.close(); resolve(asked.result); };
    transaction.onabort = () => { opening.result.close(); reject(transaction.error); };
  };
});

const opened = (name) => ({ id: `opened:${name}`, label: name.replace(/\.\w+$/, ""), name });

/** The SoundFont everything plays through: the default, one opened from this
 *  computer, or (run locally) one in SoundFonts/. A playback setting: it's
 *  remembered in this browser, and isn't part of a song or preset. */
export function useSoundFont(pushToast) {
  const [fonts, setFonts] = useState([DEFAULT_FONT]);
  const [id, setId] = useStoredState("mg_soundfont", DEFAULT_FONT.id);

  const pick = async (font) => {
    try {
      const file = font.name && await store("readonly", (files) => files.get(font.name));
      if (font.name && !file) throw new Error("it isn't in this browser any more");
      playWith({ ...font, file });
      setId(font.id);
    } catch (e) {
      pushToast({ type: "error", message: `Couldn't open “${font.label}”. Playing with ${DEFAULT_FONT.label}.`,
                  details: String(e?.message || e) });
      playWith(DEFAULT_FONT);
      setId(DEFAULT_FONT.id);
    }
  };

  useEffect(() => {
    Promise.all([
      getJson("/api/soundfonts").then((r) => r.soundfonts, () => []),
      store("readonly", (files) => files.getAllKeys()).catch(() => []),
    ]).then(([folder, names]) => {
      const all = [
        DEFAULT_FONT,
        ...folder.filter((name) => !DEFAULT_FONT.path.endsWith(`/${name}`)).map((name) => ({
          id: `folder:${name}`, label: name.replace(/\.\w+$/, ""), path: `soundfonts/${encodeURIComponent(name)}` })),
        ...names.map(opened),
      ];
      setFonts(all);
      pick(all.find((f) => f.id === id) || DEFAULT_FONT);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /** Open a file from this computer. It stays here: nothing is uploaded. */
  const open = async (file) => {
    const font = opened(file.name);
    playWith({ ...font, file });
    setId(font.id);
    setFonts((all) => [...all.filter((f) => f.id !== font.id), font]);
    try {
      await store("readwrite", (files) => files.put(file, file.name));
    } catch (e) {
      pushToast({ type: "warning", message: `“${font.label}” plays now, but there's no room to remember it.`,
                  details: String(e?.message || e) });
    }
  };

  const forget = async (font) => {
    await store("readwrite", (files) => files.delete(font.name)).catch(() => {});
    setFonts((all) => all.filter((f) => f.id !== font.id));
    pick(DEFAULT_FONT);
  };

  return { fonts, font: fonts.find((f) => f.id === id) || DEFAULT_FONT, pick, open, forget };
}
