// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React from "react";

export const TABS = [
  ["listen", "▸ Listen"], ["library", "◈ Library"], ["song", "♫ Song"],
  ["editor", "⚙ Editor"], ["docs", "❐ Docs"],
];

export default function TabBar({ tab, onTab }) {
  return (
    <nav className="tabbar">
      {TABS.map(([id, label]) => (
        <button key={id} className={"tab" + (tab === id ? " on" : "")} onClick={() => onTab(id)}>
          {label}
        </button>
      ))}
    </nav>
  );
}
