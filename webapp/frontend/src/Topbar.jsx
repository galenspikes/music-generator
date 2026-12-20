// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useRef } from "react";
import { Slider } from "./controls.jsx";

/** The header: brand, site links, and the transport (tempo, SoundFont, new
 *  take, the status lamp, help). */
export default function Topbar({ bpm, onBpmChange, soundFont, onNewTake, status, elapsed, onHelp }) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="logo">◇</span>
        <div>
          <h1>CAPRICORN</h1>
          <p>chords, grooves and songs · every knob exposed</p>
          <p className="byline">
            by <a href="https://github.com/galenspikes">Galen Spikes</a>
          </p>
        </div>
      </div>
      <nav className="topnav">
        <a href="https://galenspikes.github.io/music-generator/" target="_blank" rel="noreferrer">Home</a>
        <a href="https://galenspikes.github.io/music-generator/chords.html" target="_blank" rel="noreferrer">Chords</a>
        <a href="https://galenspikes.github.io/music-generator/chordbuilder/" target="_blank" rel="noreferrer">ChordBuilder</a>
        <a href="https://github.com/galenspikes/music-generator" target="_blank" rel="noreferrer">GitHub</a>
      </nav>
      <div className="transport">
        <div className="transport-bpm" title="Tempo">
          <span className="transport-bpm-label">BPM</span>
          <Slider value={bpm} min={40} max={300} step={1} onChange={onBpmChange} />
        </div>
        <SoundFontPicker {...soundFont} />
        <button className="run" title="reroll the seed for a fresh variation" onClick={onNewTake}>
          ⚄ new take
        </button>
        <span className={`lamp lamp-${status}`} />
        <span className="statustext">
          {status === "generating" ? `generating ${elapsed.toFixed(1)}s` : status}
        </span>
        {status === "generating" && elapsed > 5 && (
          <span className="gen-reassure" role="status">
            complex parameters — hang on…
          </span>
        )}
        <button className="help-btn" title="Keyboard shortcuts (?)"
          aria-label="keyboard shortcuts" onClick={onHelp}>?</button>
      </div>
    </header>
  );
}

/* The SoundFont everything plays through. One opened from this computer stays in
   this browser until it's removed. */
function SoundFontPicker({ fonts, font, pick, open, forget }) {
  const fileRef = useRef(null);
  return (
    <div className="soundfont">
      <select className="dropdown soundfont-select" value={font.id} title="SoundFont: the sounds it plays with"
        onChange={(e) => {
          if (e.target.value === "open") fileRef.current.click();
          else pick(fonts.find((f) => f.id === e.target.value));
        }}>
        {fonts.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
        <option value="open">Open a SoundFont…</option>
      </select>
      <input ref={fileRef} type="file" accept=".sf2,.sf3" hidden aria-label="SoundFont file"
        onChange={(e) => { if (e.target.files[0]) open(e.target.files[0]); e.target.value = ""; }} />
      {font.id.startsWith("opened:") && (
        <button className="soundfont-forget" title={`Remove ${font.label} from this browser`}
          aria-label={`remove ${font.label}`} onClick={() => forget(font)}>×</button>
      )}
    </div>
  );
}
