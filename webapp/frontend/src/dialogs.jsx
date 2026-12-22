// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useState } from "react";
import { count } from "@shared/visits.js";
import { isTitleTaken, savePreset, savePresetAsTitled } from "@shared/backend.js";
import { HOME_PRESET } from "./util.js";

/** An overlay dialog; clicking outside it closes it. */
export function Modal({ className = "", onClose, children }) {
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className={"modal" + (className ? ` ${className}` : "")} onClick={(e) => e.stopPropagation()}>
        {children}
      </div>
    </div>
  );
}

/** Save the current spec as a preset, optionally also as the home preset
 *  the app boots into. `onSaved` gets the title. */
export function SavePresetDialog({ spec, onClose, onSaved, pushToast }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [asHome, setAsHome] = useState(false);
  const [taken, setTaken] = useState(null); // the preset that has this title

  const save = async () => {
    const name = title.trim();
    if (!name || !spec) return;
    try {
      await savePresetAsTitled({ title: name, spec, description, replace: taken });
      count("saved");
      if (asHome) await savePreset(HOME_PRESET, { spec, title: name, description });
      await onSaved(name);
      onClose();
    } catch (e) {
      if (isTitleTaken(e)) { setTaken(e.structured.name); return; }
      pushToast({ type: "error", message: "Couldn't save the preset.", details: String(e.message || e) });
    }
  };

  return (
    <Modal onClose={onClose}>
      <h3>Save as Preset</h3>
      <div className="modal-field">
        <label>Preset name:</label>
        <input
          type="text"
          placeholder="My Cool Groove"
          value={title}
          onChange={(e) => { setTitle(e.target.value); setTaken(null); }}
          onKeyDown={(e) => { if (e.key === "Enter" && !taken) save(); }}
        />
        {taken && (
          <div className="modal-hint" role="alert">
            You already have a preset called “{title.trim()}”. Replace it, or choose another name.
          </div>
        )}
      </div>
      <div className="modal-field">
        <label>Description:</label>
        <textarea
          placeholder="(optional)"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          rows={3}
        />
      </div>
      <label className="modal-checkbox">
        <input type="checkbox" checked={asHome} onChange={(e) => setAsHome(e.target.checked)} />
        Also use as my home preset (loads on startup)
      </label>
      <div className="modal-actions">
        <button onClick={onClose}>Cancel</button>
        <button onClick={save} disabled={!title.trim()}>{taken ? "Replace" : "Save"}</button>
      </div>
    </Modal>
  );
}

/** The first-visit welcome. */
export function WelcomeDialog({ onDismiss, onStartHome, onStartGroove }) {
  return (
    <Modal className="welcome" onClose={onDismiss}>
      <h3>Welcome to Capricorn</h3>
      <p className="welcome-teaser">You're at home: one chord, held. Change it, or
        turn a knob, and press play to hear where that takes you.</p>
      <div className="modal-actions">
        <button className="welcome-primary" onClick={onStartHome}>▸ Start at home</button>
        <button onClick={onStartGroove}>Start with a groove</button>
      </div>
      <div className="welcome-hint">Press <kbd>?</kbd> any time for keyboard shortcuts.</div>
    </Modal>
  );
}

/** The keyboard-shortcuts help (see useKeyboardShortcuts). */
export function ShortcutsDialog({ onClose }) {
  return (
    <Modal className="shortcuts" onClose={onClose}>
      <h3>Keyboard shortcuts</h3>
      <ul className="shortcut-list">
        <li><span><kbd>⌘/Ctrl</kbd> + <kbd>Enter</kbd></span> Play / stop</li>
        <li><span><kbd>⌘/Ctrl</kbd> + <kbd>S</kbd></span> Download MIDI</li>
        <li><span><kbd>?</kbd></span> Show / hide this help</li>
        <li><span><kbd>Esc</kbd></span> Close dialogs</li>
      </ul>
      <p className="shortcut-note">Reset, Export and Import live in the bar above
        the player.</p>
      <div className="modal-actions">
        <button onClick={onClose}>Close</button>
      </div>
    </Modal>
  );
}
