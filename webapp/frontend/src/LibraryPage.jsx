// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";
import { deletePreset, loadPresetSpec, savePreset } from "@shared/backend.js";
import { AS_TYPED, HOME_PRESET, matchesFilter } from "./util.js";

/** The Library tab: folders of the demos, songs and presets, filtered by one
 *  search box. A song that is a demo is listed with the demos. */
export default function LibraryPage({ library, filter, onFilterChange, currentSong, currentDemo,
                                      onOpenDemo, onOpenSong, onOpenPreset, pushToast }) {
  const { demos, songs, presets, refreshPresets } = library;
  const demoNames = new Set(demos.map((d) => d.name));

  const removePreset = async (name, ev) => {
    ev.stopPropagation(); // don't trigger the row's onClick (load)
    if (typeof window !== "undefined" && !window.confirm(`Delete preset "${name}"?`)) return;
    try {
      await deletePreset(name);
      await refreshPresets();
    } catch (e) {
      pushToast({ type: "error", message: `Couldn't delete “${name}”. ${e.message}` });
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
      pushToast({ type: "error", message: `Couldn't make “${name}” the home preset. ${e.message}` });
    }
  };

  const openDemo = (name) => onOpenDemo(demos.find((d) => d.name === name));
  const demoMeta = (d) => `${d.kind} · ${Math.floor(d.seconds / 60)}:${String(d.seconds % 60).padStart(2, "0")}`;
  const folders = [
    { key: "demos", label: "Demos", items: demos, onOpen: openDemo, active: currentDemo, meta: demoMeta },
    { key: "mysongs", label: "My Songs", items: songs.filter((s) => s.user), onOpen: onOpenSong, active: currentSong },
    { key: "songs", label: "Songs", items: songs.filter((s) => !s.user && !demoNames.has(s.name)),
      onOpen: onOpenSong, active: currentSong },
    { key: "presets", label: "Presets", items: presets, onOpen: onOpenPreset, active: null, presets: true },
  ].map((f) => ({ ...f, items: f.items.filter((it) => matchesFilter(filter, it.title, it.description)) }))
    .filter((f) => f.items.length > 0);
  const savedAnything = presets.length > 0 || songs.some((s) => s.user);

  return (
    <section className="library-page">
      <input {...AS_TYPED}
        className="textfield mono lib-filter"
        placeholder="filter songs & presets…"
        value={filter}
        onChange={(e) => onFilterChange(e.target.value)}
      />
      {filter && folders.length === 0 && <p className="lib-empty">Nothing matches that.</p>}
      {folders.map((f) => (
        <details className="lib-folder" key={f.key} open>
          <summary className="lib-folder-head">
            <span className="lib-folder-caret">▸</span>
            <span className="lib-folder-name">{f.label}</span>
            <span className="lib-folder-count">{f.items.length}</span>
          </summary>
          <div className="lib-table" role="list">
            {f.items.map((it) => (
              <LibraryRow key={it.name} item={it} active={f.active === it.name}
                isPreset={!!f.presets} onOpen={f.onOpen} meta={f.meta ? f.meta(it) : null}
                onMakeHome={makeHome} onDelete={removePreset} />
            ))}
          </div>
        </details>
      ))}
      {!filter && !savedAnything && (
        <p className="lib-empty">Nothing saved yet. Save keeps the groove or the song you're on, and it shows up here.</p>
      )}
    </section>
  );
}

// A div, not a <button>: preset rows carry their own action buttons, and
// buttons can't nest.
function LibraryRow({ item, active, isPreset, onOpen, meta, onMakeHome, onDelete }) {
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
      <span className="lib-row-meta">{meta ?? (item.saved ? item.saved.slice(0, 10) : "")}</span>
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
