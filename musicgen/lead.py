# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Lead/hook generator: a monophonic, motif-based melody over the changes.

The lead is the part a listener hums — distinct from the SATB soprano (which
voices harmony) and from a section's authored ``melody`` (a literal tune).
Here a short *motif* is stated and then developed across the section:

- **Motif**: user-authored in the scale-degree grammar (``q1 e2 e3 q5``, see
  :mod:`melody`), or generated from a rhythm-cell pool + a stepwise contour
  walk (``density`` picks the pool, busier or sparser).
- **Phrase plan**: one phrase as long as the motif (a generated one lasts four
  beats), cycling call-and-response — statement, response (or silence, per
  ``rests``), restatement fitted to the current chord, development (inversion /
  sequence) — with a cadence snap at the end of the section.
- **Realization** (the hybrid pitch rule): degrees resolve against the
  section key/mode scale; a phrase's first note, and the first note over each
  new chord, snap to the nearest tone of the chord sounding under them, so the
  line meets the harmony where it changes and otherwise keeps the motif's
  steps. There is no bar: no beat is strong because of where it falls.

Randomness comes from the module-level :mod:`random` stream, so ``--seed``
makes the lead reproducible. Depends on :mod:`musicgen.notes` and :mod:`musicgen.melody`.
"""

from __future__ import annotations

import random

from musicgen import melody as mel
from musicgen.melody import MelodyNote
from musicgen.notes import ChordDef, clamp_to_range
from musicgen.ramp import at

__all__ = ["LEAD_DEFAULTS", "LEAD_REGISTERS", "PHRASE_BEATS", "build_lead_events",
           "generate_motif"]

# What a lead plays with when a song or the settings don't say: its sound, how busy a
# generated motif is, how often an answering phrase stays silent, and where it sits.
LEAD_DEFAULTS = {"instrument": "sax", "density": 0.5, "rests": 0.3, "register": "high"}

# Playable window per register choice (MIDI note bounds for the lead line).
LEAD_REGISTERS: dict[str, tuple[int, int]] = {
    "low": (48, 72),   # C3–C5
    "mid": (55, 79),   # G3–G5
    "high": (62, 86),  # D4–D6
}

PHRASE_BEATS = 4.0  # how long a generated motif lasts; a written one sets its own

# Rhythm cells per density tier: durations in beats, None = rest. Each cell
# sums to PHRASE_BEATS with silence built in — the space is part of the hook.
_RHYTHM_CELLS: dict[str, list[list[float | None]]] = {
    "sparse": [
        [1.0, None, 1.0, 1.0, None],            # rests: 0.5-beat placeholders
        [1.5, 0.5, None, 1.0, None],
        [2.0, 1.0, None, None],
    ],
    "medium": [
        [0.5, 0.5, 1.0, None, 0.5, 0.5, None],
        [1.0, 0.5, 0.5, 1.0, None, None],
        [0.5, 0.5, 0.5, 0.5, 1.0, None, None],
    ],
    "busy": [
        [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, None, None],
        [0.25, 0.25, 0.5, 0.5, 0.5, 1.0, None, None],
        [0.5, 0.25, 0.25, 0.5, 0.5, 0.5, 0.5, None, None],
    ],
}
_REST_SLOT = 0.5  # each None above stands for this much silence


def _density_tier(density: float) -> str:
    if density < 0.35:
        return "sparse"
    if density < 0.7:
        return "medium"
    return "busy"


def generate_motif(density: float = 0.5, rng=None) -> list[MelodyNote]:
    """Invent a four-beat motif: a rhythm cell from the density tier plus a
    stepwise contour walk over scale degrees (leaps resolve by step back).
    Ends on a stable degree (1/3/5) so restatements feel grounded."""
    r = rng or random
    cell = r.choice(_RHYTHM_CELLS[_density_tier(density)])
    degrees: list[int] = []
    cur = r.choice((1, 3, 5))
    pending_resolve = 0
    n_notes = sum(1 for d in cell if d is not None)
    for i in range(n_notes):
        degrees.append(cur)
        if i == n_notes - 2:
            # aim the last note at the nearest stable degree (any octave, so
            # a walk that has climbed doesn't plunge back to the base octave)
            stable = [s + 7 * k for s in (1, 3, 5) for k in (-1, 0, 1)]
            cur = min(stable, key=lambda s: abs(s - cur))
            continue
        if pending_resolve:
            cur += -1 if pending_resolve > 0 else 1  # step back after a leap
            pending_resolve = 0
        else:
            step = r.choices((-1, 1, -2, 2, 4), weights=(30, 34, 12, 14, 10))[0]
            if abs(step) > 2:
                pending_resolve = step
            cur += step
    out: list[MelodyNote] = []
    it = iter(degrees)
    for dur in cell:
        if dur is None:
            out.append(MelodyNote(None, 0, 0, _REST_SLOT, True))
        else:
            deg = next(it)
            octave, idx = divmod(deg - 1, 7)
            out.append(MelodyNote(idx + 1, 0, octave, dur, False))
    return out


def _motif_beats(notes: list[MelodyNote]) -> float:
    return sum(n.beats for n in notes)


def _span_at(spans: list[tuple[float, float, ChordDef]],
             when: float) -> ChordDef | None:
    for start, end, chord in spans:
        if start <= when < end:
            return chord
    return spans[-1][2] if spans else None


def _nearest_chord_tone(target: int, chord: ChordDef, lo: int, hi: int) -> int:
    cands = [n for n in range(lo, hi + 1) if n % 12 in chord.pcs]
    if not cands:
        return clamp_to_range(target, lo, hi)
    return min(cands, key=lambda n: abs(n - target))


def _realize_phrase(notes: list[MelodyNote],
                    phrase_start: float,
                    spans: list[tuple[float, float, ChordDef]],
                    key_pc: int,
                    scale: list[int],
                    lo: int,
                    hi: int,
                    shift: int | None
                    ) -> tuple[list[tuple[float, float, int, bool]], int | None]:
    """Realize one phrase's notes onto the global beat frame.

    Hybrid pitch rule: each degree resolves against the section scale on a
    fixed octave line, transposed once into the register (``shift``, chosen
    at the section's first note and kept for the rest) so every melodic
    interval sounds exactly as written — including leaps — with per-note
    octave folding only when the line drifts past the register edge. The
    phrase's first note, and the first note over a chord other than the one
    under the note before it, snap to the nearest tone of the chord underneath.
    Returns (events, shift).
    """
    out: list[tuple[float, float, int, bool]] = []
    when = phrase_start
    center = (lo + hi) // 2
    heard: ChordDef | None = None  # the chord under the phrase's last note
    for note in notes:
        if note.is_rest or note.degree is None:
            when += note.beats
            continue
        val = (key_pc + scale[(note.degree - 1) % 7] + note.accidental
               + 12 * note.octave)
        if shift is None:
            shift = 12 * round((center - val) / 12)
        pitch = val + shift
        while pitch < lo:
            pitch += 12
        while pitch > hi:
            pitch -= 12
        chord = _span_at(spans, when)
        if chord is not None and (not out or chord != heard):
            pitch = _nearest_chord_tone(pitch, chord, lo, hi)  # meet the harmony
        heard = chord
        out.append((when, note.beats, pitch, note.straight))
        when += note.beats
    return out, shift


def _develop(motif: list[MelodyNote],
             chord: ChordDef | None,
             key_pc: int,
             scale: list[int],
             device: str) -> list[MelodyNote]:
    """Apply a development device to the motif (v2: the hook grows)."""
    if device == "fit" and chord is not None:
        shift = mel._root_degree_in_scale(chord.root_pc, key_pc, scale)
        return mel.transpose_diatonic(motif, shift)
    if device == "invert":
        axis = next((n.degree for n in motif if not n.is_rest), 1)
        return mel.invert(motif, axis_degree=axis)
    if device == "sequence":
        return mel.transpose_diatonic(motif, -1)
    return motif


def build_lead_events(spans: list[tuple[float, float, ChordDef]],
                      key_pc: int,
                      mode: str,
                      *,
                      motif_text: str | None = None,
                      density: float = 0.5,
                      rests: float = 0.3,
                      register: str = "high",
                      rng=None
                      ) -> list[tuple[float, float, int, bool]]:
    """Build the lead line for one section.

    ``spans`` = [(start_beats, end_beats, ChordDef)] covering the section from
    beat 0; the returned ``[(when, dur, midi_note, straight)]`` events are in the same
    (section-relative) beat frame; ``straight`` for a note of a fitted group, which
    swing leaves where it is. ``motif_text`` (scale-degree grammar) is
    developed as-is when given, else a motif is generated per ``density``.
    ``rests`` is the probability that a response phrase stays silent
    (call-and-response space). ``register`` picks the playable window.
    Either can move (a :mod:`ramp`): ``rests`` is read at each answer, and
    ``density`` at each statement, where a generated motif is made again if it
    has moved to another tier.
    """
    if not spans:
        return []
    r = rng or random
    total = spans[-1][1]
    lo, hi = LEAD_REGISTERS.get(str(register).lower(), LEAD_REGISTERS["high"])
    scale = mel.scale_for(mode)
    written = bool(motif_text and str(motif_text).strip())
    if written:
        motif = mel.parse_melody(str(motif_text))
    else:
        motif = generate_motif(at(density, 0.0), rng=rng)
        tier = _density_tier(at(density, 0.0))
    phrase_len = _motif_beats(motif)  # a written motif's own length, unpadded

    events: list[tuple[float, float, int, bool]] = []
    shift: int | None = None
    phrase_idx = 0
    pos = 0.0
    while pos < total - 1e-6:
        slot = phrase_idx % 4
        chord = _span_at(spans, pos)
        if slot == 0:
            if not written and not isinstance(density, (int, float)) \
                    and _density_tier(at(density, pos)) != tier:
                tier = _density_tier(at(density, pos))
                motif = generate_motif(at(density, pos), rng=rng)
                phrase_len = _motif_beats(motif)
            notes = motif                      # statement
        elif slot == 1:
            if r.random() < max(0.0, min(1.0, at(rests, pos))):
                notes = None                   # response space: silence
            else:
                notes = _develop(motif, chord, key_pc, scale, "fit")
        elif slot == 2:
            notes = _develop(motif, chord, key_pc, scale, "fit")
        else:
            device = r.choice(("invert", "sequence"))
            notes = _develop(motif, chord, key_pc, scale, device)
        if notes is not None:
            phrase_events, shift = _realize_phrase(
                notes, pos, spans, key_pc, scale, lo, hi, shift)
            events.extend(phrase_events)
        phrase_idx += 1
        pos += phrase_len

    # truncate at the section boundary, then cadence: land the final note on
    # a tone of the chord it sounds over, whatever beat it falls on
    events = [(w, min(d, total - w), n, s) for (w, d, n, s) in events
              if w < total - 1e-6]
    if events:
        w, d, n, s = events[-1]
        chord = _span_at(spans, w)
        if chord is not None:
            events[-1] = (w, d, _nearest_chord_tone(n, chord, lo, hi), s)
    return events
