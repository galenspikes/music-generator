"""Composition: progressions, chord families, and timelines.

Builds chord progressions from a key plan (:func:`build_progression`) using the
chord-family pickers (triads, sevenths, ninths, extended, quartal, sus, add6,
lydian-dominant, chromatic mediants), then lays them onto beats
(:func:`place_chords`), voices them (:func:`voice_chords`, :func:`voice_dense`)
and turns those into playable harmony/bass events (:func:`build_harmony_events`). Depends on notes, chord_tokens and voicing.
"""
import random

from musicgen.errors import SpecError
from musicgen.events import CHORDS, BlockChord, Event, Note, lane_rests
from musicgen.notes import VOICE_ORDER, ChordDef, parse_key_name
from musicgen.ramp import at
from musicgen.suggest import not_one_of
from musicgen.chord_tokens import parse_colon_key_token
from musicgen.voicing import (
    build_arpeggio_events, build_bass_line, build_counterpoint_lines, realize_SATB, realize_dense)

# A step shorter than this is rounding, not music: a fitted group's thirds added up as
# floats can fall a hair short of where a section ends.
_EPS = 1e-9

__all__ = [
    "CHORD_FAMILIES",
    "CHORD_ORDERS",
    "make_triad",
    "make_seventh",
    "make_ninth",
    "make_quartal",
    "make_sus",
    "make_add6",
    "make_lyd_dom",
    "chromatic_mediant_from_key",
    "next_mode_picker",
    "make_extended_chord",
    "build_progression",
    "place_chords",
    "voice_chords",
    "voice_dense",
    "build_chord_timeline",
    "build_harmony_events",
]


def _invert_offsets(offs: list[int], inversion: int) -> list[int]:
    """
    Rotate semitone offsets upward by 'inversion' steps.
    We *raise* the rotated elements by +12 so order stays ascending.
    Example: [0,4,7,11], inv=1 -> [4,7,11,12]
    """
    if not offs or inversion <= 0:
        return offs[:]
    inv = inversion % len(offs)
    head = offs[:inv]
    tail = offs[inv:]
    head = [x + 12 for x in head]
    return sorted(tail + head)


def _pcs_from_offsets(pc_root: int, offs_abs: list[int]) -> list[int]:
    """Make unique pitch classes (0–11) from absolute offsets."""
    return sorted({(pc_root + o) % 12 for o in offs_abs})


def _apply_random_inversion(pc_root: int,
                            offs: list[int],
                            max_inv: int | None = None,
                            rng=None) -> list[int]:
    """
    Pick a random inversion and return pitch classes.
    max_inv can cap how deep inversions go (defaults to size-1).
    ``rng`` is any random.Random-like source (defaults to the global module).
    """
    if not offs:
        return []
    r = rng or random
    lim = (len(offs) - 1) if max_inv is None else min(max_inv, len(offs) - 1)
    inv = r.randint(0, max(0, lim))
    offs_inv = _invert_offsets(offs, inv)
    return _pcs_from_offsets(pc_root, offs_inv)


def make_triad(pc_root: int,
               quality: str | None = None,
               is_minor_key: bool = False,
               rng=None) -> list[int]:
    if quality is None:
        quality = "min" if is_minor_key else "maj"
    offs = [0, 4, 7] if quality == "maj" else [0, 3, 7]
    return _apply_random_inversion(pc_root, offs, rng=rng)


def make_seventh(pc_root: int, is_minor_key: bool = False, rng=None) -> list[int]:
    # Choose a quality that fits the key center more often
    r = rng or random
    if is_minor_key:
        bank = r.choice([[0, 3, 7, 10], [0, 3, 7, 11]])  # m7 or m(maj7)
    else:
        bank = r.choice([[0, 4, 7, 11], [0, 4, 7, 10]])  # maj7 or dom7
    return _apply_random_inversion(pc_root, bank, rng=rng)


def make_ninth(pc_root: int, is_minor_key: bool = False, rng=None) -> list[int]:
    variants = ([[0, 3, 7, 10, 14], [0, 3, 7, 14], [0, 4, 7, 10, 14]]
                if is_minor_key else [[0, 4, 7, 11, 14], [0, 4, 7, 10, 14],
                                      [0, 4, 7, 14]])
    offs = (rng or random).choice(variants)
    return _apply_random_inversion(pc_root, offs, rng=rng)


def make_quartal(pc_root: int, is_minor_key: bool = False, rng=None) -> list[int]:
    # stacked 4ths, 1–4–7–10(–13) flavor
    offs = [0, 5, 10, 15]  # extendable if you like: add 20 for a 5th tone
    return _apply_random_inversion(pc_root, offs, rng=rng)


def make_sus(pc_root: int, is_minor_key: bool = False, rng=None) -> list[int]:
    offs = (rng or random).choice([[0, 2, 7], [0, 5, 7]])  # sus2 or sus4
    return _apply_random_inversion(pc_root, offs, rng=rng)


def make_add6(pc_root: int, is_minor_key: bool = False, rng=None) -> list[int]:
    # classic add6 (major color); feel free to branch on is_minor_key if desired
    offs = [0, 4, 7, 9]
    return _apply_random_inversion(pc_root, offs, rng=rng)


def make_lyd_dom(pc_root: int, is_minor_key: bool = False, rng=None) -> list[int]:
    # 1, 3, #4, b7 (can add 9/13 later)
    offs = [0, 4, 6, 10]
    return _apply_random_inversion(pc_root, offs, rng=rng)


# If you have other families, route them through _apply_random_inversion the same way.


def chromatic_mediant_from_key(pc_key: int,
                               is_minor_key: bool = False,
                               rng=None
                              ) -> tuple[int, list[int]]:
    """Pick a chromatic mediant (±3 or ±4 semitones) and choose maj/min by common-tone vs key triad."""
    candidates = [(pc_key + d) % 12 for d in (3, 9, 4, 8)]
    root = (rng or random).choice(candidates)
    key_triad = {
        (pc_key + o) % 12 for o in ([0, 3, 7] if is_minor_key else [0, 4, 7])
    }
    maj = {(root + o) % 12 for o in [0, 4, 7]}
    minr = {(root + o) % 12 for o in [0, 3, 7]}
    pcs = sorted(maj) if len(maj &
                             key_triad) >= len(minr &
                                               key_triad) else sorted(minr)
    return root, pcs


def next_mode_picker(modes: list[str], order: str, rng=None):
    """Return a callable that yields the next chord family per step."""
    if not modes:
        modes = ["extended-chords"]
    if order == "roundrobin":
        idx = {"i": 0}

        def rr():
            m = modes[idx["i"] % len(modes)]
            idx["i"] += 1
            return m

        return rr
    # random (duplicates in modes act as weighting)
    r = rng or random

    def rnd():
        return r.choice(modes)

    return rnd


def make_extended_chord(pc_root: int, is_minor_key: bool = False, rng=None) -> list[int]:
    """
    Pick from 9/11/13 families with key-sensitive 3rd/7th, then apply a random inversion.
    """
    pools_major = [
        [0, 4, 7, 11, 14],  # maj9
        [0, 4, 7, 10, 14],  # dom9
        [0, 4, 7, 11, 14, 17],  # maj9(11)
        [0, 4, 7, 10, 14, 21],  # 13
    ]
    pools_minor = [
        [0, 3, 7, 10, 14],  # min9
        [0, 3, 7, 14],  # m(add9)
        [0, 3, 7, 10, 14, 17],  # min9(11)
        [0, 3, 7, 10, 14, 21],  # min13
    ]
    offs = (rng or random).choice(pools_minor if is_minor_key else pools_major)
    # allow inversions up to the number of chord tones - 1
    return _apply_random_inversion(pc_root, offs, rng=rng)


def _on_root(make):
    """A chord maker as a family: the chord sits on the key's own root."""
    def family(pc_root: int, is_minor_key: bool = False, rng=None) -> tuple[int, list[int]]:
        return pc_root, make(pc_root, is_minor_key=is_minor_key, rng=rng)
    return family


# What a bare root can become: family name -> maker, taking the key's root and
# returning (chord root, pitch classes). The one list of family names.
CHORD_FAMILIES = {
    "chromatic-mediants": chromatic_mediant_from_key,
    "extended-chords": _on_root(make_extended_chord),
    "triads": _on_root(make_triad),
    "sevenths": _on_root(make_seventh),
    "ninths": _on_root(make_ninth),
    "quartal": _on_root(make_quartal),
    "sus": _on_root(make_sus),
    "add6": _on_root(make_add6),
    "lyd-dom": _on_root(make_lyd_dom),
}

# How the next family is picked when several are on (see next_mode_picker).
CHORD_ORDERS = ("random", "roundrobin")


def build_progression(keys: list[str],
                      chord_modes: list[str],
                      order: str,
                      max_chords: int | None = None,
                      rng=None) -> list[ChordDef]:
    """Return chord definitions cycling through the provided key plan.

    Each key token is either explicit (a colon token like ``C::maj7``, which
    maps straight to its ChordDef) or a bare root (``C``, ``Gm``), for which a
    chord is *generated* from one of the enabled ``chord_modes`` families
    (triads, sevenths, extended-chords, quartal, …). ``order`` picks how the
    next family is chosen when several are on: ``'random'`` or round-robin.

    The progression length: ``max_chords`` when given; otherwise one pass of
    the key ring if any token is explicit (an authored chart plays as
    written), else four passes (bare roots are a palette, not a chart).

    Example::

        chords = build_progression(["C", "Am", "F", "G"],
                                   ["sevenths"], order="random")
        tl = build_chord_timeline(chords, beats_total=32.0, base_len_beats=2.0)
    """

    key_ring = keys[:] if keys else [
        "C", "G", "D", "A", "E", "B", "Gb", "Db", "Ab", "Eb", "Bb", "F"
    ]
    colon_tokens_present = any(
        isinstance(k, str) and ":" in k for k in key_ring)
    if max_chords is not None:
        count = max_chords
    elif colon_tokens_present:
        count = len(key_ring)
    else:
        count = len(key_ring) * 4

    pick = next_mode_picker(chord_modes, order, rng=rng)

    seq: list[ChordDef] = []
    i = 0
    while len(seq) < count:
        kname = key_ring[i % len(key_ring)]
        colon_def = parse_colon_key_token(kname) if isinstance(
            kname, str) and ":" in kname else None
        if colon_def:
            seq.append(colon_def)
            i += 1
            continue

        rkey, is_minor_key = parse_key_name(kname)
        mode = pick()

        make = CHORD_FAMILIES.get(mode)
        if make is None:
            raise SpecError(f"Chord family {not_one_of(mode, CHORD_FAMILIES)}")
        chord_root, chord_pcs = make(rkey, is_minor_key=is_minor_key, rng=rng)

        pcs = tuple(sorted({n % 12 for n in chord_pcs}))
        seq.append(ChordDef(root_pc=chord_root, pcs=pcs, label=mode))
        i += 1

    return seq


def place_chords(
        seq: list[ChordDef],
        beats_total: float,
        base_len_beats: float,
        interrupters: list[list[tuple[float, str, bool]]] | None = None,
        chord_fill_rate: float = 0.0,
        rng=None,
        straight: list[float] | None = None,
) -> list[tuple[float, float, ChordDef]]:
    """
    When each chord of ``seq`` (cycled) sounds: [(when_beats, dur_beats, chord)].
    At each step, either place a straight chord slice of base_len_beats,
    or (with probability chord_fill_rate) place a random interrupter motif.
    Both are read where the step starts, so either can move (a :mod:`ramp`).
    The steps run to beats_total (the last one cut short there); a written
    rest (``r``) in a motif is a gap, wherever it falls — at the end too.
    ``straight``, if given, gets the onset of each chord from a fitted group (a
    tuplet), which swing leaves where it is.
    """
    out: list[tuple[float, float, ChordDef]] = []
    r = rng or random
    pos = 0.0
    i = 0
    while seq and pos < beats_total - _EPS:
        rate = at(chord_fill_rate, pos)
        use_intr = (interrupters and rate > 0.0 and r.random() < rate)
        motif = r.choice(interrupters) if use_intr else [(at(base_len_beats, pos), 'c', False)]
        for beats, flag, fitted in motif:
            dur = min(beats, beats_total - pos)
            if dur <= _EPS:
                break
            if flag == 'c':
                out.append((pos, dur, seq[i % len(seq)]))
                if fitted and straight is not None:
                    straight.append(pos)
            pos += dur
        i += 1
    return out


def voice_chords(
        placed: list[tuple[float, float, ChordDef]],
        static: bool = False,
        prev_sop: int | None = None,
        bass_anchor: int = 43,
) -> list[tuple[float, float, tuple[int, int, int, int]]]:
    """
    Placed chords (:func:`place_chords`) in four voices, led from one to the
    next: [(when_beats, dur_beats, (s,a,t,b))].

    `static=True` freezes the voicing across an unchanged chord: identical
    consecutive (root, pcs, bass) reuse the exact previous (s,a,t,b) instead of
    re-voicing through `realize_SATB` (whose anti-stagnation logic would
    otherwise wobble the soprano between two chord tones every hit).

    `prev_sop`/`bass_anchor` seed the voice-leading state (the soprano note
    and bass register to lead from for the very first chord); pass the
    previous section's final (soprano, bass) to keep the arrangement's voices
    continuous across a section boundary instead of resetting each section.
    """
    out: list[tuple[float, float, tuple[int, int, int, int]]] = []
    last: tuple | None = None
    for when, dur, chord in placed:
        key = (chord.root_pc, tuple(sorted(chord.pcs)), chord.bass_pc)
        if not (static and key == last):
            voicing = realize_SATB(prev_sop, chord.root_pc, list(chord.pcs),
                                   bass_pc=chord.bass_pc, bass_anchor=bass_anchor)
        out.append((when, dur, voicing))
        prev_sop, _alto, _tenor, bass_anchor = voicing
        last = key
    return out


def voice_dense(placed: list[tuple[float, float, ChordDef]]
                ) -> list[tuple[float, float, list[int]]]:
    """Placed chords (:func:`place_chords`) with every tone voiced."""
    return [(when, dur, realize_dense(chord.root_pc, list(chord.pcs), chord.bass_pc,
                                      stack=chord.stack))
            for when, dur, chord in placed]


def build_chord_timeline(
        seq: list[ChordDef],
        beats_total: float,
        base_len_beats: float,
        interrupters: list[list[tuple[float, str, bool]]] | None = None,
        chord_fill_rate: float = 0.0,
        static: bool = False,
        prev_sop: int | None = None,
        bass_anchor: int = 43,
        rng=None,
) -> list[tuple[float, float, tuple[int, int, int, int]]]:
    """:func:`place_chords`, then :func:`voice_chords`."""
    return voice_chords(
        place_chords(seq, beats_total, base_len_beats, interrupters, chord_fill_rate, rng=rng),
        static, prev_sop, bass_anchor)


def build_harmony_events(
        chord_tl: list[tuple[float, float, tuple[int, int, int, int]]],
        *,
        satb_style: str,
        bass_style: str = "follow",
        bass_step: float = 0.5,
        bass_kick_times: list[float] | None = None,
        counterpoint_step: float = 0.25,
        counterpoint_suspension_prob: float = 0.0,
        counterpoint_anticipation_prob: float = 0.0,
        split_stems: bool = True,
        when_offset: float = 0.0,
        end_beats: float | None = None,
        arpeggio_voices: tuple[str, ...] = VOICE_ORDER,
        logger=None,
        rng=None,
) -> list[Event]:
    """Turn a chord timeline into playable harmony + bass events.

    `arpeggio_voices` are the voices an arpeggio runs through (a melody takes the
    soprano's; a custom bass style takes the bass's).

    `when_offset` shifts every event in time so a section can be placed on a
    global timeline. Each silence in the chord timeline (a written ``r`` in a
    chord interrupter) comes out as a :class:`events.Rest` on the chord lane,
    up to ``end_beats`` (the timeline's length, before the offset; default:
    where its last chord ends).

    `bass_kick_times` (kick-hit onsets from the section's own drum timeline,
    in the same beat coordinates as `chord_tl` — see
    :func:`percussion.kick_onsets`) locks the independent bass line's timing
    to the kick instead of the even `bass_step` subdivision; see
    :func:`voicing.build_bass_line`.
    """
    events: list[Event] = []
    off = when_offset

    custom_bass = bass_style not in ("follow", None)
    if custom_bass and not split_stems:
        if logger:
            logger.warning(
                "--bass-style needs split stems (bass needs its own channel); "
                "falling back to 'follow'.")
        custom_bass = False

    if satb_style == "counterpoint":
        voice_lines = build_counterpoint_lines(chord_tl, counterpoint_step,
                                               counterpoint_suspension_prob,
                                               counterpoint_anticipation_prob,
                                               rng=rng)
        for voice, parts in voice_lines.items():
            if custom_bass and voice == "bass":
                continue
            events += [Note(when + off, dur, voice, note)
                       for when, dur, note in parts if dur > 0.0]
    elif satb_style == "arpeggio":
        free = tuple(v for v in arpeggio_voices if not (custom_bass and v == "bass"))
        events += [Note(start + off, dur, voice, note)
                   for voice, start, dur, note in build_arpeggio_events(
                       chord_tl, counterpoint_step, free)
                   if dur > 0.0]
    elif custom_bass:
        # block upper voices as per-voice events so the SATB bass is omitted
        for when, dur, (s, a, t, _b) in chord_tl:
            events += [Note(when + off, dur, "soprano", s),
                       Note(when + off, dur, "alto", a),
                       Note(when + off, dur, "tenor", t)]
    else:
        events += [BlockChord(when + off, dur, notes) for when, dur, notes in chord_tl]

    if end_beats is None:
        end_beats = max((when + dur for when, dur, _n in chord_tl), default=0.0)

    # a custom bass replaces the SATB bass ("none" drops it: no bass at all), and
    # plays on through the chords' rests to the end
    if custom_bass and bass_style != "none":
        events += [Note(when + off, dur, "bass", note)
                   for when, dur, note in build_bass_line(
                       chord_tl, bass_style, bass_step, kick_times=bass_kick_times,
                       until=end_beats)]
    events += lane_rests([(when + off, dur) for when, dur, _n in chord_tl],
                         CHORDS, off, end_beats + off)
    return events
