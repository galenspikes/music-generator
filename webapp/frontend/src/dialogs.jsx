// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useState } from "react";
import { savePreset } from "./backend.js";
import { HOME_PRESET, slugify } from "./util.js";

/** An overlay dialog; clicking outside it closes it. */
function Modal({ className = "", onClose, children }) {
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className={"modal" + (className ? ` ${className}` : "")} onClick={(e) => e.stopPropagation()}>
        {children}
      </div>
    </div>
  );
}

/** Save the current spec as a preset, optionally also as the home preset
 *  the app boots into. */
export function SavePresetDialog({ spec, onClose, onSaved, pushToast }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [asHome, setAsHome] = useState(false);

  const save = async () => {
    if (!title || !spec) return;
    try {
      await savePreset(slugify(title), { spec, title, description });
      if (asHome) await savePreset(HOME_PRESET, { spec, title, description });
      await onSaved();
      onClose();
    } catch (e) {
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
          onChange={(e) => setTitle(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") save(); }}
        />
        {title && <div className="modal-hint">saves as: {slugify(title)}</div>}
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
        <button onClick={save} disabled={!title}>Save</button>
      </div>
    </Modal>
  );
}

/** The first-visit welcome. */
export function WelcomeDialog({ onDismiss, onPlayDemo, onStartFresh }) {
  return (
    <Modal className="welcome" onClose={onDismiss}>
      <h3>Welcome to the Music Generator</h3>
      <p className="welcome-teaser">Edit a chord or turn a knob — it regenerates
        and plays instantly.</p>
      <div className="modal-actions">
        <button className="welcome-primary" onClick={onPlayDemo}>▸ Play the demo</button>
        <button onClick={onStartFresh}>Start fresh</button>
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
