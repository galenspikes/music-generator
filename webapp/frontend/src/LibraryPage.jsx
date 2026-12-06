// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";
import LeadSheetImport from "./LeadSheetImport.jsx";
import { deletePreset, loadPresetSpec, savePreset } from "./backend.js";
import { HOME_PRESET, matchesFilter } from "./util.js";

/** The Library tab: a lead-sheet importer, then folders of songs, theory
 *  demos and presets, filtered by one search box. */
export default function LibraryPage({ library, filter, onFilterChange, currentSong,
                                      onOpenSong, onOpenDemo, onOpenPreset, onImportLeadSheet }) {
  const { songs, presets, demos, refreshPresets } = library;

  const removePreset = async (name, ev) => {
    ev.stopPropagation(); // don't trigger the row's onClick (load)
    if (typeof window !== "undefined" && !window.confirm(`Delete preset "${name}"?`)) return;
    try {
      await deletePreset(name);
      await refreshPresets();
    } catch (e) {
      console.log("Delete failed:", e.message);
    }
  };

  const makeHome = async (name, ev) => {
    ev.stopPropagation();
    try {
      const data = await loadPresetSpec(name);
      const meta = presets.find((p) => p.name === name);
      await savePreset(HOME_PRESET, { spec: data.spec, title: meta?.title || name,
                                      description: meta?.description || "" });
      await refreshPresets();
    } catch (e) {
      console.log("Set-as-home failed:", e.message);
    }
  };

  const folders = [
    { key: "mysongs", label: "My Songs", items: songs.filter((s) => s.user), onOpen: onOpenSong, active: currentSong },
    { key: "songs", label: "Songs", items: songs.filter((s) => !s.user), onOpen: onOpenSong, active: currentSong },
    ...[...new Set(demos.map((d) => d.category))].map((cat) => ({
      key: `theory-${cat}`, label: `Theory · ${cat}`, closed: true,
      items: demos.filter((d) => d.category === cat), onOpen: onOpenDemo, active: null,
    })),
    { key: "presets", label: "Presets", items: presets, onOpen: onOpenPreset, active: null, presets: true },
  ].map((f) => ({ ...f, items: f.items.filter((it) => matchesFilter(filter, it.title, it.description)) }))
    .filter((f) => f.items.length > 0);

  return (
    <section className="library-page">
      <input
        className="textfield mono lib-filter"
        placeholder="filter songs & presets…"
        value={filter}
        onChange={(e) => onFilterChange(e.target.value)}
      />
      <div className="lib-section">
        <div className="lib-section-label">Import lead sheet</div>
        <LeadSheetImport onLoad={onImportLeadSheet} />
      </div>
      {folders.map((f) => (
        // Theory folders start closed (33 rows), but open while filtering.
        <details className="lib-folder" key={f.key} open={!f.closed || !!filter}>
          <summary className="lib-folder-head">
            <span className="lib-folder-caret">▸</span>
            <span className="lib-folder-name">{f.label}</span>
            <span className="lib-folder-count">{f.items.length}</span>
          </summary>
          <div className="lib-table" role="list">
            {f.items.map((it) => (
              <LibraryRow key={it.name} item={it} active={f.active === it.name}
                isPreset={!!f.presets} onOpen={f.onOpen}
                onMakeHome={makeHome} onDelete={removePreset} />
            ))}
          </div>
        </details>
      ))}
    </section>
  );
}

// A div, not a <button>: preset rows carry their own action buttons, and
// buttons can't nest.
function LibraryRow({ item, active, isPreset, onOpen, onMakeHome, onDelete }) {
  const isHome = isPreset && item.name === HOME_PRESET;
  return (
    <div
      role="listitem"
      tabIndex={0}
      className={"lib-row" + (active ? " active" : "")}
      onClick={() => onOpen(item.name)}
      onKeyDown={(ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); onOpen(item.name); } }}
      title={item.description || item.title || item.name}
    >
      <span className="lib-row-title">
        {isHome && <span className="lib-home-badge" title="loads on startup">⌂</span>}
        {item.title || item.name}
      </span>
      <span className="lib-row-desc">{item.description || ""}</span>
      <span className="lib-row-meta">{item.saved ? item.saved.slice(0, 10) : ""}</span>
      <span className="lib-row-actions">
        {isPreset && !isHome && (
          <button className="lib-card-action" title="set as home (loads on startup)"
            onClick={(ev) => onMakeHome(item.name, ev)}>⌂</button>
        )}
        {isPreset && (
          <button className="lib-card-action lib-card-delete" title="delete preset"
            onClick={(ev) => onDelete(item.name, ev)}>×</button>
        )}
      </span>
    </div>
  );
}
