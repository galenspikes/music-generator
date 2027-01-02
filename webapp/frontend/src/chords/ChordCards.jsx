// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The harmony editor's build mode: the chart as cards to tap. A chord card has
// its root, quality, inversion, bass and ×N; a group card holds chords and
// repeats them; anything else stays as the text it was. ▸ plays a card the way
// the patch voices it (`strike`). What each card is called comes from the engine.
import React from "react";
import { ROOTS, isBare, plainRecipe, segmentsById, serializeToken } from "@shared/chordTokens.js";
import { Dice, InversionPicker, NotePicker, RecipePicker, Stepper } from "./pickers.jsx";
import { AS_TYPED } from "../util.js";

/** A chord card's text, played once: its ×N is for the chart, not the tap. */
const once = (chord) => serializeToken({ ...chord, rep: 1 });

/** What a new card holds: the home chord. */
export const homeChord = () => ({ kind: "chord", root: "C", recipe: "maj7", inv: "", bass: "", rep: 1 });

const choice = (items) => items[Math.floor(Math.random() * items.length)];

/** A random root and quality, and now and then an inversion. */
function rolled(chord, recipes) {
  const recipe = recipes.length ? choice(recipes) : null;
  const most = recipe ? recipe.intervals.length - 1 : 0;
  const inv = most >= 1 && Math.random() < 0.4 ? String(1 + Math.floor(Math.random() * most)) : "";
  return { ...chord, root: choice(ROOTS), recipe: recipe ? recipe.name : "maj7", inv, bass: "" };
}

/** Each card's chords rerolled, in a group too. */
const reroll = (block, recipes) =>
  block.kind === "group" ? { ...block, chords: block.chords.map((c) => rolled(c, recipes)) }
    : block.kind === "chord" ? rolled(block, recipes) : block;

const moved = (list, i, by) => {
  const next = [...list];
  next.splice(i + by, 0, ...next.splice(i, 1));
  return next;
};

/** ↑ ↓ ×, and the dice where there's something to reroll. */
function Arrange({ what, onRoll, onMove, onRemove, canUp, canDown }) {
  return (
    <div className="cc-arrange">
      {onRoll && <Dice onRoll={onRoll} label={what} />}
      <button className="cc-mini" onClick={() => onMove(-1)} disabled={!canUp} aria-label={`Move ${what} earlier`}>↑</button>
      <button className="cc-mini" onClick={() => onMove(1)} disabled={!canDown} aria-label={`Move ${what} later`}>↓</button>
      <button className="cc-mini cc-remove" onClick={onRemove} aria-label={`Remove ${what}`}>×</button>
    </div>
  );
}

function Strike({ onStrike, disabled, label }) {
  return (
    <button className="cc-strike" onClick={onStrike} disabled={disabled} aria-label={label} title={label}>▸</button>
  );
}

function ChordCard({ block, recipes, parsed, strike, onChange, arrange }) {
  if (block.kind === "raw") {
    return (
      <div className="cc-card cc-raw">
        <Strike onStrike={() => strike(block.text, parsed?.chords?.length || 1)} disabled={!parsed} label="Play" />
        <input value={block.text} {...AS_TYPED} aria-label="Token"
          onChange={(e) => onChange({ text: e.target.value })} />
        <Arrange what="token" {...arrange} />
      </div>
    );
  }
  // A bare root's inversions are those of the plain triad it becomes.
  const recipe = recipes.find((r) => r.name === plainRecipe(block.recipe));
  return (
    <div className="cc-card">
      <div className="cc-top">
        <Strike onStrike={() => strike(once(block), 1)} disabled={!parsed} label="Play chord" />
        <span className="cc-label">{parsed ? parsed.label : "…"}</span>
        <Arrange what="chord" onRoll={() => onChange(rolled(block, recipes))} {...arrange} />
      </div>
      <div className="cc-fields">
        <NotePicker label="Root" value={block.root} onChange={(root) => onChange({ root })} />
        <RecipePicker value={block.recipe} recipes={recipes}
          onChange={(name) => onChange(isBare(name) ? { recipe: name, inv: "", bass: "" } : { recipe: name, inv: "" })} />
        <InversionPicker value={block.inv} maxInversion={recipe ? recipe.intervals.length - 1 : 3}
          onChange={(inv) => onChange({ inv })} />
        <NotePicker label="Bass" value={block.bass} allowNone onChange={(bass) => onChange({ bass })} />
        <Stepper value={block.rep} onChange={(rep) => onChange({ rep })} />
      </div>
    </div>
  );
}

function GroupCard({ block, recipes, byId, strike, onChange, arrange }) {
  const { chords } = block;
  const setChords = (next) => (next.length ? onChange({ chords: next }) : arrange.onRemove());
  return (
    <div className="cc-card cc-group">
      <div className="cc-top">
        <Strike onStrike={() => strike(chords.map(once).join(", "), chords.length)}
          disabled={!byId.has(block.id)} label="Play group once" />
        <span className="cc-label">group</span>
        <Stepper value={block.rep} onChange={(rep) => onChange({ rep })} />
        <Arrange what="group" onRoll={() => onChange(reroll(block, recipes))} {...arrange} />
      </div>
      <div className="cc-inner">
        {chords.map((c, i) => (
          <ChordCard key={i} block={c} recipes={recipes} parsed={byId.get(c.id)} strike={strike}
            onChange={(patch) => setChords(chords.map((d, j) => (j === i ? { ...d, ...patch } : d)))}
            arrange={{
              onMove: (by) => setChords(moved(chords, i, by)),
              onRemove: () => setChords(chords.filter((_, j) => j !== i)),
              canUp: i > 0, canDown: i < chords.length - 1,
            }} />
        ))}
        <button className="cadd" onClick={() => setChords([...chords, homeChord()])}>
          + chord to group
        </button>
      </div>
    </div>
  );
}

/** Every block of the chart as a card. `parsed` is the engine's reading of
 *  exactly these blocks, or null while it's on its way. The blocks are read
 *  again from the text after every change, so cards go by their place: a token
 *  being typed keeps its focus. */
export default function ChordCards({ blocks, setBlocks, recipes, parsed, strike }) {
  const byId = parsed?.ok ? segmentsById(blocks, parsed.segments) : new Map();
  const set = (i, patch) => setBlocks(blocks.map((b, j) => (j === i ? { ...b, ...patch } : b)));
  return (
    <div className="harm-build">
      {blocks.map((b, i) => {
        const arrange = {
          onMove: (by) => setBlocks(moved(blocks, i, by)),
          onRemove: () => setBlocks(blocks.filter((_, j) => j !== i)),
          canUp: i > 0, canDown: i < blocks.length - 1,
        };
        const props = { block: b, recipes, strike, onChange: (patch) => set(i, patch), arrange };
        return b.kind === "group"
          ? <GroupCard key={i} byId={byId} {...props} />
          : <ChordCard key={i} parsed={byId.get(b.id)} {...props} />;
      })}
      <div className="cc-actions">
        <button className="cadd" onClick={() => setBlocks([...blocks, homeChord()])}>+ chord</button>
        <button className="cadd" onClick={() => setBlocks([...blocks, { kind: "group", rep: 2, chords: [homeChord()] }])}>
          + group
        </button>
        <Dice onRoll={() => setBlocks(blocks.map((b) => reroll(b, recipes)))} label="every chord"
          disabled={!blocks.length} className="cadd" />
      </div>
    </div>
  );
}
