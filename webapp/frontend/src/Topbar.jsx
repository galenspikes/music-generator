// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";
import { Slider } from "./controls.jsx";
import { SOUND_BANKS } from "./hooks/useSoundBank.js";

/** The header: brand, site links, and the transport (tempo, sound bank, new
 *  take, the status lamp, help). */
export default function Topbar({ bpm, onBpmChange, soundBank, onNewTake, status, elapsed, onHelp }) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="logo">◇</span>
        <div>
          <h1>MUSIC&nbsp;GENERATOR</h1>
          <p>a token-DSL music box · every knob exposed</p>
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
        <SoundBankPicker soundBank={soundBank} />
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

/* Which sound bank the browser plays through. Only two public banks exist in
   the format the player can load; a custom-URL field covers anyone hosting
   their own. */
function SoundBankPicker({ soundBank }) {
  const { bank, setBank, customUrl, setCustomUrl } = soundBank;
  const current = SOUND_BANKS.find((b) => b.id === bank);
  return (
    <div className="soundbank">
      <select className="dropdown soundbank-select" value={bank}
        onChange={(e) => setBank(e.target.value)} title="Sound bank (browser playback)">
        {SOUND_BANKS.map((b) => <option key={b.id} value={b.id}>{b.label}</option>)}
        <option value="custom">Custom URL…</option>
      </select>
      {bank === "custom" && (
        <input
          className="textfield mono soundbank-url"
          placeholder="https://.../soundfont-dir"
          value={customUrl}
          onChange={(e) => setCustomUrl(e.target.value)}
        />
      )}
      {current?.note && (
        <span className="info soundbank-note" data-tip={current.note} tabIndex={0}
          role="button" aria-label={current.note}>⚠</span>
      )}
    </div>
  );
}
