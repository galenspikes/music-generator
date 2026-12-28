// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useRef } from "react";

/** The bar above the deck: what's loaded, and the patch actions. Without `onSave` it
 *  has no Save: the Song tab has the song's own. */
export default function SongBar({ title, onNew, onSave, onHome, onExport, onImport }) {
  const fileRef = useRef(null); // hidden <input type=file> behind Import
  return (
    <div className="songbar">
      <span className="song-current">{title}</span>
      <div className="song-actions">
        <button className="btn-new" onClick={onNew}>+ New</button>
        {onSave && <button className="btn-save" onClick={onSave}>Save</button>}
        <button className="btn-ghost" title="Back home: one Cmaj7, held, every control where it starts"
          onClick={onHome}>⌂ Home</button>
        <button className="btn-ghost" title="Export these settings as a JSON file"
          onClick={onExport}>⤓ Export</button>
        <button className="btn-ghost" title="Import a settings file (.json), or a song file (.yml)"
          onClick={() => fileRef.current && fileRef.current.click()}>⤒ Import</button>
        <input ref={fileRef} type="file" accept="application/json,.json,.yml,.yaml"
          style={{ display: "none" }}
          onChange={(e) => { onImport(e.target.files?.[0]); e.target.value = ""; }} />
      </div>
    </div>
  );
}
