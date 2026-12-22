// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// Browsable/searchable grid of saved chord progressions ("patches"): load,
// delete. Renaming is saving the open progression under a new title. Loading
// over unsaved work (`unsaved`) asks first.
import React, { useEffect, useMemo, useState } from "react";
import { parseKeys } from "@shared/backend.js";
import { listProgressions, deleteProgression } from "./progressionStore.js";
import { segmentLabels } from "./segmentLabels.js";

function formatSaved(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "";
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export default function Library({ onLoad, onDeleted, currentName, unsaved, active }) {
  const [items, setItems] = useState([]);
  const [labelsByKeys, setLabelsByKeys] = useState({});
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [confirmLoad, setConfirmLoad] = useState(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");

  const refresh = () =>
    listProgressions()
      .then((list) => setItems([...list].sort((a, b) => (b.saved || "").localeCompare(a.saved || ""))))
      .catch(() => {});

  // Re-fetch whenever this tab becomes active (not just on first mount) —
  // Builder and Library both stay mounted now (see App.jsx) so a save made
  // while this tab was hidden needs to show up when you switch back to it.
  useEffect(() => {
    setConfirmDelete(null);
    setConfirmLoad(null);
    setError("");
    if (active) refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active]);

  useEffect(() => {
    items.forEach((p) => {
      if (labelsByKeys[p.keys]) return;
      parseKeys(p.keys)
        .then((r) => setLabelsByKeys((m) => ({ ...m, [p.keys]: segmentLabels(r.segments) })))
        .catch(() => {});
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items]);

  const handleDelete = (name) => {
    deleteProgression(name)
      .then(() => {
        onDeleted(name);
        return refresh();
      })
      .catch((e) => setError(`Not deleted. ${e.message}`));
    setConfirmDelete(null);
  };

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (p) => p.title.toLowerCase().includes(q) || (p.tags || []).some((t) => t.toLowerCase().includes(q))
    );
  }, [items, search]);

  return (
    <div className="library">
      {items.length > 0 && (
        <input
          className="library-search"
          type="search"
          placeholder="search by title or tag…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      )}
      {error && (
        <div className="save-error" role="alert">
          {error}
        </div>
      )}
      {items.length === 0 && (
        <div className="library-empty">No saved progressions yet — build one and tap Save to Library.</div>
      )}
      {items.length > 0 && filtered.length === 0 && (
        <div className="library-empty">no progressions match "{search}"</div>
      )}
      <div className="library-grid">
        {filtered.map((p) => (
          <div className={"library-card" + (p.name === currentName ? " current" : "")} key={p.name}>
            <div className="library-card-head">
              <span className="library-card-title">
                {p.title}
                {p.name === currentName && <span className="current-badge">editing</span>}
              </span>
              {p.tempo != null && <span className="library-card-tempo">{p.tempo} bpm</span>}
            </div>
            {p.saved && <div className="library-card-saved">saved {formatSaved(p.saved)}</div>}
            <div className="library-card-chips">
              {(labelsByKeys[p.keys] || []).map((l, i) => (
                <span className="mini-chip" key={i}>
                  {l}
                </span>
              ))}
            </div>
            {p.tags && p.tags.length > 0 && (
              <div className="library-card-tags">
                {p.tags.map((t) => (
                  <span className="tag-chip" key={t}>
                    {t}
                  </span>
                ))}
              </div>
            )}
            <div className="library-card-actions">
              {confirmLoad === p.name ? (
                <>
                  <button className="lib-delete-confirm" onClick={() => onLoad(p)}>
                    Discard unsaved chords
                  </button>
                  <button className="lib-delete-cancel" onClick={() => setConfirmLoad(null)}>
                    Cancel
                  </button>
                </>
              ) : (
                <button
                  className="lib-load-btn"
                  onClick={() => {
                    setConfirmDelete(null);
                    if (unsaved) setConfirmLoad(p.name);
                    else onLoad(p);
                  }}
                >
                  Load
                </button>
              )}
              {confirmDelete === p.name ? (
                <>
                  <button className="lib-delete-confirm" onClick={() => handleDelete(p.name)}>
                    Confirm delete
                  </button>
                  <button className="lib-delete-cancel" onClick={() => setConfirmDelete(null)}>
                    Cancel
                  </button>
                </>
              ) : (
                <button className="lib-delete-btn" onClick={() => {
                    setConfirmLoad(null);
                    setConfirmDelete(p.name);
                  }}>
                  Delete
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
