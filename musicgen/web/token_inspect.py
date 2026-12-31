# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Chord and percussion tokens, described for the editors: the chip strips
under the harmony and percussion fields, and the inline error marking.

:func:`parse_keys` expands a ``--keys`` chart into one entry per chord (root,
recipe, notes, pitch classes) plus its top-level structure; :func:`parse_perc`
describes each token of a drum or chord-interrupter motif. Neither raises on
bad input: the result carries the error, its suggestion and where it is.
"""

from __future__ import annotations

import json
import re
from fractions import Fraction

from musicgen.web.generation_errors import classify_exception
from musicgen.notes import DUR_MAP, parse_key_name
from musicgen.percussion.drum_map import DEFAULT_PERC_LIB, get_drum_map
from musicgen.operators import expand
from musicgen.percussion.tokens import CHORD_RHYTHM, drum_language
from musicgen.chord_tokens import key_roots, parse_colon_key_token


# Pitch-class → note name, flats (matches the engine's sharp→flat normalization).
_PCN = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]


def _split_top_level(s: str) -> list[tuple[str, int]]:
    """Comma-split, respecting [...] groups. Returns (token, start_offset)."""
    parts: list[tuple[str, int]] = []
    depth = 0
    cur = ""
    start = 0
    for i, ch in enumerate(s):
        if ch == "[":
            depth += 1
            cur += ch
        elif ch == "]":
            depth -= 1
            cur += ch
        elif ch == "," and depth == 0:
            parts.append((cur, start))
            cur = ""
            start = i + 1
        else:
            if cur == "":
                start = i
            cur += ch
    parts.append((cur, start))
    return parts


def _describe_token(tok: str) -> dict:
    """Structured description of a single chord token (strips a trailing *N)."""
    t = tok.strip()
    m = re.search(r"\*(\d+)\s*$", t)
    if m:
        t = t[:m.start()].strip()
    if ":" not in t:  # bare root — quality comes from --chords families
        pc, is_minor = parse_key_name(t)
        return {
            "token": t, "label": _PCN[pc] + ("m" if is_minor else ""),
            "root": _PCN[pc], "recipe": None,
            "inversion": None, "bass": None, "notes": [], "bare": True,
            "root_pc": pc, "pcs": [], "bass_pc": None,
        }
    cd = parse_colon_key_token(t)
    base, slash = (t.rsplit("/", 1) + [None])[:2] if "/" in t else (t, None)
    seg = [p.strip() for p in base.split(":")]
    root_part = seg[0]
    inv = seg[1] if len(seg) > 1 and seg[1] else None
    rec = seg[2] if len(seg) > 2 and seg[2] else None
    root_pc, is_minor = parse_key_name(root_part)
    recipe_name = rec or ("min" if is_minor else "maj")
    bass_name = _PCN[cd.bass_pc] if cd and cd.bass_pc is not None else None
    label = _PCN[root_pc] + recipe_name + (f"/{bass_name}" if bass_name else "")
    return {
        "token": t, "label": label, "root": _PCN[root_pc],
        "recipe": recipe_name, "inversion": int(inv) if inv else None,
        "bass": bass_name, "notes": [_PCN[p] for p in (cd.pcs if cd else ())],
        "bare": False,
        "root_pc": root_pc, "pcs": list(cd.pcs) if cd else [],
        "bass_pc": cd.bass_pc if cd else None,
    }


def _segment_keys(keys: str) -> list[dict]:
    """Top-level structure of a chart: each entry is a single chord or a
    ``[...]`` group, with its repeat count. Lets the UI show a long, repetitive
    chart compactly (e.g. ``[A G]×16`` instead of 32 chips) instead of the full
    flat expansion."""
    segs: list[dict] = []
    for tok, _off in _split_top_level(keys):
        t = tok.strip()
        if not t:
            continue
        reps = 1
        body = t
        m = re.search(r"\*(\d+)\s*$", t)
        if m:
            reps = int(m.group(1))
            body = t[:m.start()].strip()
        if body.startswith("[") and body.endswith("]"):
            segs.append({
                "type": "group", "reps": reps,
                "chords": [_describe_token(x) for x in key_roots(body[1:-1])],
            })
        else:
            d = _describe_token(body)
            d.update({"type": "chord", "reps": reps})
            segs.append(d)
    return segs


def parse_keys(keys: str) -> dict:
    """Parse a --keys chart into structured chords for the editor.

    Returns ``{ok, chords, segments, total, error, error_index, error_span}``.
    ``chords`` is the fully expanded progression (after ``*N`` / ``[...]``);
    ``segments`` is the top-level structure (chords + groups with repeat counts)
    so the UI can render long, repetitive charts compactly. ``total`` is the
    expanded chord count. On error, ``error_index``/``error_span`` point at the
    offending top-level token.
    """
    keys = keys or ""
    if not keys.strip():
        # Nothing typed is an empty chart, not key_roots' default circle.
        return {"ok": True, "chords": [], "segments": [], "total": 0, "error": None}
    try:
        expanded = key_roots(keys)
        chords = [_describe_token(t) for t in expanded]
        return {"ok": True, "chords": chords, "segments": _segment_keys(keys),
                "total": len(chords), "error": None}
    except Exception as exc:
        # Find which top-level token is to blame (best effort) for inline marking.
        err_index = err_span = None
        for idx, (tok, off) in enumerate(_split_top_level(keys)):
            if not tok.strip():
                continue
            try:
                key_roots(tok)
            except Exception:
                err_index = idx
                err_span = [off, off + len(tok)]
                break
        _etype, suggestion, _code = classify_exception(exc)
        return {"ok": False, "chords": [], "segments": [], "total": 0,
                "error": str(exc), "suggestion": suggestion,
                "error_index": err_index, "error_span": err_span}



# --- percussion / interrupter parsing (powers the perc editors' chip strips) --

def _drum_note_labels() -> dict:
    """note-number → friendly label, from the percussion library."""
    try:
        lib = json.loads(DEFAULT_PERC_LIB.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {info["note"]: info.get("label", str(info["note"]))
            for info in (lib.get("drum_map") or {}).values()
            if isinstance(info, dict) and "note" in info}


def _length_name(beats: float) -> str:
    """A step's length as written (``q``), or as a fraction of a beat for a step of a
    fitted group (``1/3``)."""
    named = {length: name for name, length in DUR_MAP.items()}
    return named.get(beats) or str(Fraction(beats).limit_denominator(960))


def _chip(written: str, beats: float, hits: list[str]) -> dict:
    return {"token": written, "ok": True, "dur": _length_name(beats), "beats": beats,
            "rest": not hits, "hits": hits}


def parse_perc(pattern: str, kind: str = "drums") -> dict:
    """Parse a percussion / interrupter motif into one chip per step it plays.

    ``kind='drums'`` uses the active drum map (perc_main / perc_interrupters);
    ``kind='chord'`` is the chord-interrupter grammar (``c``=play chord, ``r``=rest).
    ``*N`` and groups are played out, so ``qb*4`` is four chips and a fitted group's
    steps are as long as it makes them. A piece that can't be read is one bad chip, and
    the rest are still described.
    Returns ``{ok, tokens:[{token, dur, beats, rest, hits, ok, error?}], error}``.
    """
    pattern = pattern or ""
    if kind == "drums":
        note_labels = _drum_note_labels()
        language = drum_language(get_drum_map())
    else:
        language = CHORD_RHYTHM
    tokens, first_err, suggestion = [], None, None
    # Each top-level piece on its own, so a mistake is marked where it is. A group,
    # or a drum's [vel+10,prob0.5], is one piece.
    for raw, _off in _split_top_level(pattern):
        written = raw.strip()
        if not written:
            continue
        try:
            steps = expand(written, language)
        except Exception as exc:
            _etype, said, _code = classify_exception(exc)
            tokens.append({"token": written, "ok": False, "error": str(exc), "suggestion": said})
            if first_err is None:
                first_err, suggestion = str(exc), said
            continue
        for step in steps:
            if kind == "drums":
                beats, hits = step
                tokens.append(_chip(written, beats,
                                    [note_labels.get(h.note, f"n{h.note}") for h in hits]))
            else:
                beats, flag, _straight = step
                tokens.append(_chip(written, beats, ["chord"] if flag == "c" else []))
    return {"ok": first_err is None, "tokens": tokens, "error": first_err,
            "suggestion": suggestion}
