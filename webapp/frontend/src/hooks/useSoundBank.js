// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useStoredState } from "./useStoredState.js";

// Same soundfont for the main player and the instrument-preview player, so a
// preview actually matches what playback sounds like. These are the only two
// publicly-hosted soundfont directories in the browser-playable format
// html-midi-player expects (verified reachable; there is no larger public
// library of these: most .sf2 soundfonts are not usable here without an
// offline conversion step, see docs/design-notes/ui-ux-roadmap.md Thread D).
export const SOUND_BANKS = [
  { id: "sgm_plus", label: "General MIDI",
    url: "https://storage.googleapis.com/magentadata/js/soundfonts/sgm_plus" },
  { id: "salamander", label: "Salamander Piano (piano only)",
    url: "https://storage.googleapis.com/magentadata/js/soundfonts/salamander",
    note: "Acoustic grand piano samples only — other instruments will be silent or wrong." },
];

/** The sound bank the players load. A playback setting, not part of the
 *  musical spec: it isn't saved into presets or songs, only remembered in
 *  this browser. */
export function useSoundBank() {
  const [bank, setBank] = useStoredState("mg_sound_bank", SOUND_BANKS[0].id);
  const [customUrl, setCustomUrl] = useStoredState("mg_custom_soundfont", "");
  const url = bank === "custom"
    ? (customUrl || SOUND_BANKS[0].url)
    : (SOUND_BANKS.find((b) => b.id === bank)?.url || SOUND_BANKS[0].url);
  return { bank, setBank, customUrl, setCustomUrl, url };
}
