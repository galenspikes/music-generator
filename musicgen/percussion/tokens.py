# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The percussion-token mini-language: parsing text patterns into hits.

Owns :class:`PercHit`, :func:`parse_single_token` / :func:`parse_pattern` /
:func:`parse_many_patterns`, the chord-interrupter motif
grammar, and pocket-spec parsing. Depends on :mod:`~musicgen.percussion.drum_map`
(for the default drum map) and :mod:`musicgen.notes`. Grammar reference:
``docs/reference/token-grammar.md``.
"""
import math
from dataclasses import dataclass, replace

from musicgen.errors import (
    EmptyTokenError, InvalidDrumLetterError, InvalidDurationError, SpecError, TokenSyntaxError)
from musicgen.notes import DUR_MAP
from musicgen.operators import Language, expand
from musicgen.percussion.drum_map import get_drum_map

__all__ = [
    "PercHit",
    "parse_single_token",
    "parse_pattern",
    "parse_many_patterns",
    "parse_chord_interrupters",
    "parse_pocket_spec",
]


# Drum/percussion token payload
@dataclass(frozen=True)
class PercHit:
    note: int
    vel_offset: int = 0
    probability: float = 1.0
    flam: float | None = None
    # Micro-timing nudge in beats, delay-only (clamped to the hit's own slot
    # duration in MidiOut.drums_block) — "laid back" feel, e.g. a snare that
    # trails the grid slightly. Negative/early nudges would need to reach into
    # the previous slot, which isn't supported.
    timing_offset: float = 0.0
    straight: bool = False  # from a fitted group (a tuplet): swing leaves it where it is


def _letters_here(drum_map: dict[str, int]) -> str:
    """The drum letters ``drum_map`` has, for an error about one it hasn't."""
    return f"Letters here: {''.join(sorted(drum_map))}."


def parse_single_token(tok: str,
                       drum_map: dict[str, int] | None = None
                       ) -> tuple[float, list[PercHit]]:
    """
    Token grammar:
      <len><letters>  e.g., 'qbcg' (quarter: kick+snare+closed hat)
      <len>r          rest (no hits) e.g., 'er' (eighth rest)
    Letter symbols follow the active drum map (see library/percussion_library.json).
    Modifiers per letter:
      [vel±N] adjust velocity before humanisation
      [probX] plays with probability X (0–1)
      [flamX] adds a second hit X beats later (>=0)
    Returns (beats, [PercHit,...])
    """
    tok = tok.strip()
    if not tok:
        raise EmptyTokenError("Empty percussion token")
    ln = tok[0].lower()
    if ln not in DUR_MAP:
        raise InvalidDurationError(
            f"Bad duration in token '{tok}': a drum token is a length (w h q e s t), "
            "then drum letters, or r for a rest, like qb or er.")
    beats = DUR_MAP[ln]
    if len(tok) == 1:
        raise InvalidDurationError(f"Incomplete token '{tok}' (needs instruments or 'r')")
    rest = tok[1:]
    if rest.lower() == "r":
        return (beats, [])
    drum_map = drum_map or get_drum_map()
    hits: list[PercHit] = []
    i = 0
    rest_len = len(rest)
    while i < rest_len:
        ch = rest[i]
        if ch.isspace():
            i += 1
            continue
        if ch == '[':
            raise TokenSyntaxError(f"Unexpected '[' in token '{tok}'")
        key = ch.lower()
        if key not in drum_map:
            raise InvalidDrumLetterError(
                f"Unknown drum letter '{ch}' in token '{tok}'. {_letters_here(drum_map)}")
        i += 1
        vel_offset = 0
        probability = 1.0
        flam = None
        timing_offset = 0.0
        if i < rest_len and rest[i] == '[':
            end = rest.find(']', i)
            if end == -1:
                raise TokenSyntaxError(f"Unclosed modifier block in token '{tok}'")
            block = rest[i + 1:end]
            i = end + 1
            if block.strip():
                for raw in block.split(','):
                    part = raw.strip()
                    if not part:
                        continue
                    lower = part.lower()
                    if lower.startswith('vel'):
                        payload = part[3:]
                        if payload.startswith(('=', '+', '-')):
                            payload = payload[1:] if payload.startswith('=') else payload
                        payload = payload.strip()
                        if not payload:
                            raise TokenSyntaxError(
                                f"Missing velocity offset in modifier '{part}'")
                        try:
                            offset_val = int(payload)
                        except ValueError as exc:
                            raise TokenSyntaxError(
                                f"Bad velocity offset '{part}' in token '{tok}'") from exc
                        if lower.startswith('vel-') and not lower.startswith('vel-='):
                            offset_val = -abs(offset_val)
                        elif lower.startswith('vel+') and not lower.startswith('vel+='):
                            offset_val = abs(offset_val)
                        vel_offset = offset_val
                    elif lower.startswith('prob'):
                        payload = part[4:]
                        if payload.startswith('='):
                            payload = payload[1:]
                        try:
                            probability = float(payload)
                        except ValueError as exc:
                            raise TokenSyntaxError(
                                f"Bad probability '{part}' in token '{tok}'") from exc
                        probability = max(0.0, min(1.0, probability))
                    elif lower.startswith('flam'):
                        payload = part[4:]
                        if payload.startswith('='):
                            payload = payload[1:]
                        try:
                            flam_val = float(payload)
                        except ValueError as exc:
                            raise TokenSyntaxError(
                                f"Bad flam offset '{part}' in token '{tok}'") from exc
                        if flam_val < 0.0:
                            raise TokenSyntaxError(
                                f"Flam offset must be >=0 in token '{tok}'")
                        flam = flam_val
                    elif lower.startswith('to'):
                        payload = part[2:]
                        if payload.startswith(('=', '+', '-')):
                            payload = payload[1:] if payload.startswith('=') else payload
                        payload = payload.strip()
                        if not payload:
                            raise TokenSyntaxError(
                                f"Missing timing offset in modifier '{part}'")
                        try:
                            offset_val = float(payload)
                        except ValueError as exc:
                            raise TokenSyntaxError(
                                f"Bad timing offset '{part}' in token '{tok}'") from exc
                        if lower.startswith('to-') and not lower.startswith('to-='):
                            offset_val = -abs(offset_val)
                        elif lower.startswith('to+') and not lower.startswith('to+='):
                            offset_val = abs(offset_val)
                        timing_offset = offset_val
                    else:
                        raise TokenSyntaxError(
                            f"Unknown modifier '{part}' in token '{tok}'")
        note_val = drum_map[key]
        hits.append(
            PercHit(note=note_val,
                    vel_offset=int(vel_offset),
                    probability=probability,
                    flam=flam,
                    timing_offset=timing_offset))
    return (beats, hits)


def drum_language(drum_map: dict[str, int]) -> Language:
    """The drum pattern's language for :func:`musicgen.operators.expand`, with these letters."""
    return Language(
        "drum pattern", lambda tok: parse_single_token(tok, drum_map), lengths=DUR_MAP,
        length=lambda step: step[0], modifiers=True,
        fit=lambda step, beats: (beats, [replace(hit, straight=True) for hit in step[1]]))


def parse_pattern(text: str,
                  drum_map: dict[str, int] | None = None
                  ) -> list[tuple[float, list[PercHit]]]:
    """
    Comma-separated percussion tokens -> list of (beats, hits), with ``*N``, groups and
    fitted groups (``[eb,eg,eg]=q``) played out (:mod:`musicgen.operators`).
    Preserves commas inside [...] modifier blocks (e.g., [vel+10,prob0.5]).
    Example: "qb,eg,ecg[vel+5,prob0.8],er,eb"
    """
    return expand(text, drum_language(drum_map or get_drum_map()))


def parse_many_patterns(items: list[str],
                        drum_map: dict[str, int] | None = None
                        ) -> list[list[tuple[float, list[PercHit]]]]:
    """List of pattern strings -> list of parsed patterns, without the empty ones:
    they last no time, so a drum line can't be filled with them."""
    drum_map = drum_map or get_drum_map()
    return [pattern for s in items if (pattern := parse_pattern(s, drum_map))]


def _chord_step(tok: str) -> tuple[float, str, bool]:
    length, flag = tok[:1].lower(), tok[1:].lower()
    if length not in DUR_MAP or flag not in ("c", "r"):
        raise TokenSyntaxError(
            f"Bad chord interrupter token '{tok}': it should be a length "
            f"({', '.join(DUR_MAP)}), then c for the chord or r for a rest")
    return (DUR_MAP[length], flag, False)


CHORD_RHYTHM: Language = Language(
    "chord rhythm", _chord_step, lengths=DUR_MAP, length=lambda step: step[0],
    fit=lambda step, beats: (beats, step[1], True))


def parse_chord_interrupters(
        motifs: list[str]) -> list[list[tuple[float, str, bool]]]:
    """
    Motif token grammar (chords): same lengths; 'c' means play chord, 'r' rest, with
    ``*N``, groups and fitted groups (``[qc,qc,qc]=h``). Each step is (beats, flag,
    straight): straight for a step from a fitted group, which swing leaves alone.
    Example: "ec,er,sc" -> [(0.5,'c',False), (0.5,'r',False), (0.25,'c',False)]
    Empty motifs are left out: they last no time.
    """
    return [seq for m in motifs if (seq := expand(m, CHORD_RHYTHM))]


def parse_pocket_spec(spec: str,
                      drum_map: dict[str, int] | None = None) -> dict[int, float]:
    """Parse a pocket spec like ``"c:0.03,d:0.02"`` into {midi_note: beats}.

    Each entry is <drum letter>:<delay in beats>; the delay is applied by
    :func:`musicgen.percussion.timeline.apply_pocket`. Raises
    :class:`errors.InvalidDrumLetterError` for an unknown letter and
    :class:`errors.SpecError` for anything else it can't read.
    """
    drum_map = drum_map or get_drum_map()
    out: dict[int, float] = {}
    for part in (p.strip() for p in (spec or "").split(",") if p.strip()):
        letter, _, raw = (s.strip() for s in part.partition(":"))
        try:
            beats = float(raw)
        except ValueError:
            beats = math.nan
        if not (math.isfinite(beats) and beats >= 0.0):
            raise SpecError("The drum pocket should be 'letter:beats', like 'c:0.03', "
                            f"with beats 0 or more, not {part!r}.")
        if letter.lower() not in drum_map:
            raise InvalidDrumLetterError(
                f"Unknown drum letter '{letter}' in pocket spec. {_letters_here(drum_map)}")
        out[drum_map[letter.lower()]] = beats
    return out
