// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The progression-building screen: a tap-driven list of chord cards (and
// [a,b,c]*N groups), a transport to play/preview, and a pinned add/randomize
// action bar. No text/number entry for chord data anywhere in this tree.
// (Save lives in App's sticky top deck; navigation and the playback HUD too.)
import React, { useEffect, useRef, useState } from "react";
import ChordCard, { MODES } from "./ChordCard.jsx";
import GroupCard from "./GroupCard.jsx";
import { parseKeys } from "@shared/backend.js";
import { loadingText, onFont } from "@shared/sound/sound.js";
import { count } from "@shared/visits.js";
import { ROOTS, makeId, segmentsById } from "@shared/chordTokens.js";
import { blocksToModes, sentKeys, toBlocks } from "./tokenFormat.js";
import { realizeChord } from "./chordNotes.js";
import { playChord, playSustain, playArpeggio, playProgression, stopAll, INSTRUMENTS } from "./audio.js";
import Stepper from "./Stepper.jsx";
import RandomizeControl from "./RandomizeControl.jsx";
import { summarizeSegments, labelForSegment } from "./segmentLabels.js";

const MIN_BPM = 40;
const MAX_BPM = 220;
// Sanity cap on how many chords a single "Play progression" tap will
// play — a progression can legitimately expand to thousands of chords (e.g. a
// *1000 repeat). This many last ten minutes at the slowest tempo, which is as
// much audio as a phone can hold.
const MAX_PLAYBACK_CHORDS = 200;
// Roughly how long a one-shot solo tap sounds, so the HUD clears itself after
// the note fades rather than lingering as if still playing.
const STRIKE_HUD_MS = 1400;
const ARP_STEP_MS = 150;
const PREVIEW_BPM = 160; // a group on its own

const randomChoice = (arr) => arr[Math.floor(Math.random() * arr.length)];

// A random root/quality (and sometimes a real inversion — 1..maxInv, never 0,
// which is just root position) and play mode for a chord. Shared by "+ chord" and the
// randomize (🎲) buttons.
function randomChordFields(recipes) {
  const chosen = recipes && recipes.length ? randomChoice(recipes) : null;
  const root = randomChoice(ROOTS);
  const recipe = chosen ? chosen.name : "maj7";
  const maxInv = chosen ? Math.max(0, chosen.intervals.length - 1) : 0;
  const inv = maxInv >= 1 && Math.random() < 0.4 ? String(1 + Math.floor(Math.random() * maxInv)) : "";
  return { root, recipe, inv, bass: "", mode: randomChoice(MODES).id };
}

function randomChordBlock(recipes) {
  return { kind: "chord", id: makeId(), rep: 1, ...randomChordFields(recipes) };
}

export default function Builder({
  initialKeys,
  initialModes,
  recipes,
  instrumentId,
  setInstrumentId,
  bpm,
  setBpm,
  onChange,
  onStatus,
}) {
  const [blocks, setBlocks] = useState(() => toBlocks(initialKeys, initialModes));
  const [parsed, setParsed] = useState({ ok: true, segments: [], byId: new Map() });
  const [soundError, setSoundError] = useState("");
  const [waiting, setWaiting] = useState(false); // to hear what was played last
  const [font, setFont] = useState({});
  const [activeId, setActiveId] = useState(null);
  const [live, setLive] = useState(false);
  // The step list currently feeding the HUD, plus the index within it that is
  // sounding right now (-1 = nothing playing). `playSteps` carries labels so
  // the monitor can name each chord as it goes by.
  const [playSteps, setPlaySteps] = useState([]);
  const [playPos, setPlayPos] = useState(-1);
  const debounce = useRef(null);
  const hudTimer = useRef(null);
  const latest = useRef(null); // what `waiting` is about

  const keys = sentKeys(blocks);
  const modes = blocksToModes(blocks);
  const modesKey = modes.join();

  useEffect(() => {
    onChange({ keys, modes });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [keys, modesKey]);

  useEffect(() => {
    clearTimeout(debounce.current);
    debounce.current = setTimeout(() => {
      parseKeys(keys)
        .then((r) => setParsed({ ...r, byId: r.ok ? segmentsById(blocks, r.segments) : new Map() }))
        .catch(() => {});
    }, 200);
    return () => clearTimeout(debounce.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [keys]);

  // "+ new" and Load put another Builder in this one's place.
  useEffect(() => stopAll, []);
  useEffect(() => onFont(setFont), []);

  const setBlock = (i, patch) => setBlocks((bs) => bs.map((b, j) => (j === i ? { ...b, ...patch } : b)));

  const addChord = () => setBlocks((bs) => [...bs, randomChordBlock(recipes)]);

  const addGroup = () => {
    const chords = [randomChordBlock(recipes), randomChordBlock(recipes)];
    setBlocks((bs) => [...bs, { kind: "group", id: makeId(), rep: 2, chords }]);
  };

  const removeBlock = (i) => setBlocks((bs) => bs.filter((_, j) => j !== i));
  const moveBlock = (i, dir) =>
    setBlocks((bs) => {
      const next = [...bs];
      const [item] = next.splice(i, 1);
      next.splice(i + dir, 0, item);
      return next;
    });

  // Reroll a chord, or every chord in a group.
  const rerolled = (b) => {
    if (b.kind === "group") return { ...b, chords: b.chords.map(rerolled) };
    return b.kind === "chord" ? { ...b, ...randomChordFields(recipes) } : b;
  };
  const randomizeBlock = (i) => setBlock(i, rerolled(blocks[i]));
  const randomizeAll = () => setBlocks((bs) => bs.map(rerolled));

  const { segments, byId } = parsed;

  // --- HUD helpers ---------------------------------------------------------
  const clearHud = () => {
    clearTimeout(hudTimer.current);
    setPlayPos(-1);
  };
  // One-shot solo tap: name the chord, then clear after it fades.
  const flashHud = (label, mode, ms) => {
    clearTimeout(hudTimer.current);
    setPlaySteps([{ label, mode }]);
    setPlayPos(0);
    hudTimer.current = setTimeout(() => setPlayPos(-1), ms);
  };
  // Held solo (sustain/loop): name the chord and leave it until stopped.
  const holdHud = (label, mode) => {
    clearTimeout(hudTimer.current);
    setPlaySteps([{ label, mode }]);
    setPlayPos(0);
  };

  const stopEverything = () => {
    stopAll();
    setActiveId(null);
    setLive(false);
    clearHud();
  };

  // Every play goes through here: sounds that don't load are an error to show.
  const sound = (playing) => {
    setSoundError("");
    setWaiting(true);
    latest.current = playing;
    playing.then(() => count("played"), (e) => {
      stopEverything();
      setSoundError(e.message);
    }).finally(() => { if (latest.current === playing) setWaiting(false); });
  };

  // Strikes a single chord (top-level or nested inside a group) according to
  // its own Strike/Sustain/Arpeggio mode.
  const triggerChord = (block) => {
    const chord = byId.get(block.id);
    if (!chord || block.kind !== "chord") return;
    const { mode } = block;
    const notes = realizeChord(chord);
    if (mode === "strike") {
      sound(playChord(notes, instrumentId));
      setActiveId(null);
      flashHud(chord.label, mode, STRIKE_HUD_MS);
    } else if (mode === "arpeggio") {
      sound(playArpeggio(notes, instrumentId));
      setActiveId(null);
      flashHud(chord.label, mode, notes.length * ARP_STEP_MS + STRIKE_HUD_MS);
    } else {
      // sustain: tapping again stops it.
      if (activeId === block.id) {
        stopEverything();
      } else {
        sound(playSustain(notes, instrumentId));
        setActiveId(block.id);
        holdHud(chord.label, mode);
      }
    }
  };

  // One thing after another, shown in the HUD as it goes by.
  const playSequence = (steps, { bpm: tempo, loop = false }) => {
    setActiveId(null);
    clearTimeout(hudTimer.current);
    setPlaySteps(steps);
    setPlayPos(0);
    sound(playProgression(steps, instrumentId, { bpm: tempo, loop, onStep: setPlayPos, onEnd: clearHud }));
  };

  const stepFor = (chord, mode = "strike") => ({ notes: realizeChord(chord), mode, label: chord.label });

  // A raw (unparseable-by-the-client) top-level token — best-effort preview
  // only, using whatever the engine made of it; no per-chord mode to honor
  // since there's no card UI for it.
  const triggerRaw = (block) => {
    const segment = byId.get(block.id);
    if (!segment) return;
    if (segment.type === "group") {
      playSequence(segment.chords.map((c) => stepFor(c)), { bpm: PREVIEW_BPM });
    } else {
      setActiveId(null);
      sound(playChord(realizeChord(segment), instrumentId));
      flashHud(segment.label, "strike", STRIKE_HUD_MS);
    }
  };

  // Previews one pass through a group's own chords (ignores the group's own
  // repeat count — that's what "Play progression" is for), honoring each
  // member chord's own programmed mode.
  const previewGroup = (block) =>
    playSequence(
      block.chords.filter((c) => byId.has(c.id)).map((c) => stepFor(byId.get(c.id), c.mode)),
      { bpm: PREVIEW_BPM }
    );

  // The whole progression, one step per chord with every repeat written out (a
  // group's, and each chord's own), each step carrying that chord's play mode and
  // its label for the HUD. This is what makes "add a chord that arpeggiates,
  // then one that sustains" actually shape full-progression playback, not just
  // each chord's standalone preview tap.
  const repeat = (steps, times) => Array.from({ length: times || 1 }, () => steps).flat();
  const stepsOf = (block) => {
    const segment = byId.get(block.id);
    if (!segment) return []; // an emptied group, or not parsed yet
    if (block.kind === "group") return repeat(block.chords.flatMap(stepsOf), block.rep);
    if (block.kind === "chord") return repeat([stepFor(segment, block.mode)], block.rep);
    // No client-side structure for an unparsed token's internals — fall back
    // to the engine's own reps/shape, strike mode only.
    return repeat((segment.chords || [segment]).map((c) => stepFor(c)), segment.reps);
  };
  const programmedSteps = blocks.flatMap(stepsOf);

  // Play (or restart) the whole progression. `loop` decides whether it
  // repeats — passed explicitly so Live can start a loop before the `live`
  // state has committed.
  const play = (loop) => {
    if (programmedSteps.length) {
      playSequence(programmedSteps.slice(0, MAX_PLAYBACK_CHORDS), { bpm, loop });
    } else { // Live, and the last chord has just been removed
      stopAll();
      clearHud();
    }
  };

  // Live mode: toggling it on immediately starts a continuous loop that
  // re-renders on every edit (see the reactivity effect below); toggling off
  // stops everything. This is the "play as I change and add things" flow.
  const toggleLive = () => {
    const next = !live;
    setLive(next);
    if (next) play(true);
    else stopEverything();
  };

  // While Live is on, any change to the progression, tempo, instrument, or a
  // chord's playback mode restarts the loop with the new settings — so adding
  // a chord or flipping a mode is heard right away, no manual Stop + Play.
  useEffect(() => {
    if (live) play(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [parsed, bpm, instrumentId, modesKey]);

  // Report playback + save state up so App can render the sticky HUD and keep
  // the sticky Save button's suggested title current.
  useEffect(() => {
    const playing = playPos >= 0;
    const step = playing ? playSteps[playPos] : null;
    onStatus({
      playing,
      label: step ? step.label : "",
      pos: playPos,
      total: playSteps.length,
      mode: step ? step.mode : "",
      stepCount: programmedSteps.length,
      summary: summarizeSegments(segments),
      // Compact per-block labels for the navigation chip strip (App renders it
      // and scrolls to `chord-card-<id>` on tap).
      blocks: blocks.map((b) => ({ id: b.id, label: byId.has(b.id) ? labelForSegment(byId.get(b.id)) : "…" })),
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [playPos, playSteps, programmedSteps.length, parsed, blocks]);

  const truncated = programmedSteps.length > MAX_PLAYBACK_CHORDS;

  return (
    <div className="builder">
      <div className="builder-transport">
        <button className="transport-btn play" onClick={() => play(live)} disabled={!programmedSteps.length}>
          ▸ Play
        </button>
        <button className="transport-btn stop" onClick={stopEverything}>
          ■ Stop
        </button>
        <button
          className={"transport-btn transport-toggle" + (live ? " on" : "")}
          onClick={toggleLive}
          disabled={!programmedSteps.length && !live}
        >
          ● Live
        </button>
        <Stepper value={bpm} min={MIN_BPM} max={MAX_BPM} step={4} label="bpm" onChange={setBpm} />
        <select
          className="instrument-select"
          value={instrumentId}
          onChange={(e) => setInstrumentId(e.target.value)}
        >
          {INSTRUMENTS.map((inst) => (
            <option key={inst.id} value={inst.id}>
              {inst.label}
            </option>
          ))}
        </select>
      </div>

      {!parsed.ok && parsed.error && <div className="builder-err">⚠ {parsed.error}</div>}
      {soundError && <div className="builder-err" role="alert">⚠ {soundError}</div>}
      {waiting && font.state === "loading" && <div className="builder-note" role="status">{loadingText(font)}</div>}
      {truncated && (
        <div className="builder-note">
          Progression expands to {programmedSteps.length} chords — playback previews the first{" "}
          {MAX_PLAYBACK_CHORDS}.
        </div>
      )}

      <div className="builder-cards">
        {blocks.map((b, i) =>
          b.kind === "group" ? (
            <GroupCard
              key={b.id}
              anchorId={"chord-card-" + b.id}
              block={b}
              recipes={recipes}
              parsedById={byId}
              activeId={activeId}
              onStrikeChord={triggerChord}
              createChord={() => randomChordBlock(recipes)}
              reroll={rerolled}
              onRandomizeGroup={() => randomizeBlock(i)}
              onPreview={() => previewGroup(b)}
              onChangeGroup={(patch) => setBlock(i, patch)}
              onRemoveGroup={() => removeBlock(i)}
              onMoveUp={() => moveBlock(i, -1)}
              onMoveDown={() => moveBlock(i, 1)}
              canMoveUp={i > 0}
              canMoveDown={i < blocks.length - 1}
            />
          ) : (
            <ChordCard
              key={b.id}
              anchorId={"chord-card-" + b.id}
              block={b}
              recipes={recipes}
              parsed={byId.get(b.id)}
              active={activeId === b.id}
              onStrike={() => (b.kind === "raw" ? triggerRaw(b) : triggerChord(b))}
              onChange={(patch) => setBlock(i, patch)}
              onRandomize={() => randomizeBlock(i)}
              onRemove={() => removeBlock(i)}
              onMoveUp={() => moveBlock(i, -1)}
              onMoveDown={() => moveBlock(i, 1)}
              canMoveUp={i > 0}
              canMoveDown={i < blocks.length - 1}
            />
          )
        )}
      </div>

      {/* Primary add/randomize actions, pinned to the bottom of the viewport so
          growing the progression never means scrolling to find the buttons. */}
      <div className="builder-actions">
        <button className="action-btn" onClick={addChord}>
          + Chord
        </button>
        <button className="action-btn" onClick={addGroup}>
          + Group
        </button>
        <RandomizeControl
          onRandomize={randomizeAll}
          label="every chord"
          lockClass="action-btn lock"
          diceClass="action-btn dice"
          disabled={!blocks.length}
        />
      </div>
    </div>
  );
}
