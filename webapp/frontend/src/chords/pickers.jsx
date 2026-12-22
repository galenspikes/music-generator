// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The controls a chord card is made of, all tapped, none typed: a root or bass
// note from a grid, a quality from the recipes, an inversion, a ×N stepper, and
// a dice that a lock keeps from rerolling by accident.
import React, { useMemo, useState } from "react";
import { BARE, ROOTS } from "@shared/chordTokens.js";
import { Modal } from "../dialogs.jsx";

/** A popup to choose from; a choice or a tap outside closes it. */
function Sheet({ title, onClose, children }) {
  return (
    <Modal className="modal-wide cc-sheet" onClose={onClose}>
      <div className="cc-sheet-head">
        <h3>{title}</h3>
        <button className="cx" onClick={onClose} aria-label="Close">×</button>
      </div>
      {children}
    </Modal>
  );
}

/** A labelled chip that opens a sheet. */
function Chip({ label, value, className = "", children }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className={"cc-chip " + className} onClick={() => setOpen(true)}>
        <span className="cc-chip-label">{label}</span>
        <span className="cc-chip-value">{value}</span>
      </button>
      {open && children(() => setOpen(false))}
    </>
  );
}

/** A root, or with `allowNone` a bass note that can be none. */
export function NotePicker({ value, onChange, label, allowNone = false }) {
  return (
    <Chip label={label} value={value || "—"} className={allowNone ? "cc-bass" : "cc-root"}>
      {(close) => (
        <Sheet title={`Choose ${label.toLowerCase()}`} onClose={close}>
          <div className="cc-grid">
            {allowNone && (
              <button className={"cc-pick" + (!value ? " on" : "")} onClick={() => { onChange(""); close(); }}>
                none
              </button>
            )}
            {ROOTS.map((r) => (
              <button key={r} className={"cc-pick" + (value === r ? " on" : "")}
                onClick={() => { onChange(r); close(); }}>
                {r}
              </button>
            ))}
          </div>
        </Sheet>
      )}
    </Chip>
  );
}

/** A quality from the recipes (/api/recipes), searchable and by category, or
 *  none: a bare root, whose quality comes from the chords setting. */
export function RecipePicker({ value, recipes, onChange }) {
  const [search, setSearch] = useState("");
  const grouped = useMemo(() => {
    const q = search.trim().toLowerCase();
    const by = {};
    for (const r of recipes) {
      const text = `${r.name} ${r.description || ""} ${r.category || ""}`.toLowerCase();
      if (!q || text.includes(q)) (by[r.category || "Other"] ||= []).push(r);
    }
    return Object.entries(by);
  }, [recipes, search]);

  return (
    <Chip label="Quality" value={value === BARE ? "from the chords setting" : value} className="cc-recipe">
      {(close) => {
        const choose = (name) => { onChange(name); setSearch(""); close(); };
        return (
          <Sheet title="Choose chord quality" onClose={close}>
            <input className="cc-search" type="search" placeholder="search…" value={search}
              onChange={(e) => setSearch(e.target.value)} />
            <div className="cc-recipes">
              <button className={"cc-recipe-btn" + (value === BARE ? " on" : "")} onClick={() => choose(BARE)}>
                <code>{BARE}</code>
                <span>the root alone: the chords setting picks the quality</span>
              </button>
            </div>
            {grouped.map(([category, items]) => (
              <div key={category}>
                <div className="cc-category">{category}</div>
                <div className="cc-recipes">
                  {items.map((r) => (
                    <button key={r.name} className={"cc-recipe-btn" + (value === r.name ? " on" : "")}
                      onClick={() => choose(r.name)}>
                      <code>{r.name}</code>
                      {r.notes && <span>{r.notes.join(" ")}</span>}
                    </button>
                  ))}
                </div>
              </div>
            ))}
            {recipes.length > 0 && grouped.length === 0 && <p className="harm-hint">No quality matches "{search}".</p>}
          </Sheet>
        );
      }}
    </Chip>
  );
}

/** Root position, or which chord tone is in the bass. Inversion 0 is root
 *  position too, so it isn't offered. */
export function InversionPicker({ value, maxInversion, onChange }) {
  const current = value === "" || value == null || Number(value) === 0 ? null : Number(value);
  const ordinal = (n) => `${n}${["th", "st", "nd", "rd"][n] || "th"} inversion`;
  return (
    <div className="cc-inv" role="group" aria-label="Inversion">
      <span className="cc-chip-label">Inv</span>
      <button className={"cc-pill" + (current === null ? " on" : "")} onClick={() => onChange("")}
        title="Root position: the root is in the bass">
        root
      </button>
      {Array.from({ length: maxInversion }, (_, i) => i + 1).map((n) => (
        <button key={n} className={"cc-pill" + (current === n ? " on" : "")} onClick={() => onChange(String(n))}
          title={ordinal(n)}>
          {n}
        </button>
      ))}
    </div>
  );
}

/** − N + for a repeat count. */
export function Stepper({ value, onChange, min = 1, max = 64, label = "×" }) {
  return (
    <div className="cc-stepper">
      <span className="cc-chip-label">{label}</span>
      <button className="cc-mini" onClick={() => onChange(Math.max(min, value - 1))} disabled={value <= min}
        aria-label={`Fewer ${label}`}>−</button>
      <span className="cc-stepper-value">{value}</span>
      <button className="cc-mini" onClick={() => onChange(Math.min(max, value + 1))} disabled={value >= max}
        aria-label={`More ${label}`}>+</button>
    </div>
  );
}

/** A dice to reroll, locked until the lock is opened, so a stray tap can't
 *  replace chords you liked. */
export function Dice({ onRoll, label, disabled = false, className = "cc-mini" }) {
  const [locked, setLocked] = useState(true);
  return (
    <>
      <button type="button" className={className + " cc-lock"} onClick={() => setLocked((l) => !l)}
        aria-pressed={!locked} aria-label={locked ? `Unlock ${label} dice` : `Lock ${label} dice`}
        title={locked ? "Locked: open it to reroll" : "Open: tap to lock"}>
        {locked ? "🔒" : "🔓"}
      </button>
      <button type="button" className={className} onClick={onRoll} disabled={locked || disabled}
        aria-label={`Reroll ${label}`} title={locked ? "Open the lock to reroll" : `Reroll ${label}`}>
        🎲
      </button>
    </>
  );
}
