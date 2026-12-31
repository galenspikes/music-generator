# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Arrangement layer: sequence sections into one piece, and render it.

Everything the engine plays is rendered here. A groove is a piece of one
section (:mod:`musicgen.groove` writes it); a song is several.

A *song* is global settings plus an ordered list of *sections*. Each section
overrides the song-level `defaults` and contributes its own chords,
instrumentation, bass, percussion density, tempo, and length. Sections are laid
end-to-end on a single timeline; the existing engine builders are reused per
section with a beat offset, and program/tempo changes are emitted at the
boundaries. Sections default to a hard cut; a section can opt into a
`transition` (drum fill into the cut, crash on the next downbeat). Voice
leading (soprano line, bass register) carries across the cut so the harmony
doesn't reset each section. A section's `dynamics.intensity` scales its
velocity and percussion density, for a dynamics arc across the piece.

A number setting can move across its section: written as a path, `"start:end"`, it
plays as a :class:`ramp.Ramp`, read at the beat each lane uses it. A path's line runs
over the section as written, even when `length` cuts the section short.

A song's `layers` run beside its sections on their own timeline, from its start
to its end (:func:`lanes.build_layer`), each drawing from a random source of its
own, so a layer changes nothing else a seed plays. A song can be only layers.
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import math
import random
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from musicgen import errors
from musicgen import feel as feelmod
from musicgen import form as form_rules
from musicgen import process as proc
from musicgen.chord_tokens import key_roots
from musicgen.composition import build_progression
from musicgen.events import Control, DrumHits, Event, Program, Tempo, render_events, sort_events
from musicgen.instruments import resolve_instrument
from musicgen.lanes import (
    Drums, Layer, LayerStep, Lead, Melody, Section, VoiceLeading, build_layer, build_section)
from musicgen.lead import LEAD_DEFAULTS
from musicgen.melody import parse_melody
from musicgen.midiout import MidiOut
from musicgen.notes import DUR_MAP, MIX_CONTROLS, SUSTAIN, VOICE_ORDER, ChordDef
from musicgen.percussion.drum_map import drum_note, get_drum_map, load_drum_map_from
from musicgen.percussion.timeline import PercPlan, plan_percussion
from musicgen.percussion.tokens import PercHit, parse_chord_interrupters, parse_pocket_spec
from musicgen.ramp import Ramp, Scaled, Value, at, ends, highest, is_path, number
from musicgen.settings import MAX_SECONDS, SETTINGS, clamp
from musicgen.song_schema import MIN_STEP, MOVING, check_song, to_song

_TEMPO = next(s.kind for s in SETTINGS if s.name == "bpm")  # its limits


def _deep_merge(base: dict, override: dict | None) -> dict:
    out = copy.deepcopy(base)
    for key, val in (override or {}).items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], val)
        else:
            out[key] = copy.deepcopy(val)
    return out


def _lay_over(base: dict, override: dict | None) -> dict:
    """``base`` with the settings of ``override`` (a section's, say) on top.

    A drum groove can be chosen three ways, and ``stages`` win over ``main_key``,
    which wins over ``main``. So choosing one in ``override`` also drops the
    stronger ones in ``base``: the nearest choice is the one that plays.
    """
    perc, inherited = (override or {}).get("perc"), base.get("perc")
    if isinstance(perc, dict) and isinstance(inherited, dict):
        replaced = (("main_key", "stages") if perc.get("main") is not None
                    else ("stages",) if perc.get("main_key") else ())
        base = {**base, "perc": {k: v for k, v in inherited.items() if k not in replaced}}
    return _deep_merge(base, override)


# Song-level defaults: the settings table's (musicgen.settings), in the song
# format's names, under the settings only songs have. A section (and the song's
# own `defaults:` block) overrides these via a deep merge.
BASE_DEFAULTS: dict = _deep_merge(to_song({s.name: s.default for s in SETTINGS}), {
    # Families for bare roots (colon tokens ignore them): richer than a groove's.
    "chords": ["triads", "sevenths"],
    "chords_order": "roundrobin",
    # A real tune on top (scale-degree grammar). When set on a section it plays
    # on the soprano channel and replaces the SATB soprano for that section.
    "melody": None,
    # Lead/hook generator: a motif-based line on its own
    # 5th channel, with full SATB still playing underneath. Dict of
    # {instrument, motif, density, rests, register}; None = no lead.
    "lead": None,
    "melody_relative": "key",   # "key" (degrees vs the section scale) | "chord"
    "key": None,                # tonic name (e.g. "C", "Eb"); None -> inferred
    "mode": None,               # major/minor/dorian/...; None -> inferred
    # Named groove preset (see feel.FEEL_PRESETS): expands to swing/ghost/
    # pocket/bass-lock values between these defaults and explicit settings.
    "feel": None,
    # Dynamics arc: intensity scales chord/voice/drum velocity and perc
    # density. 1.0 keeps the engine's plain defaults (velocity base 78,
    # perc fill_rate as configured); <1 softer, >1 harder.
    "dynamics": {"intensity": 1.0},
})


@dataclass
class SongSpec:
    title: str
    tempo: int
    soundfont: str | None
    vel_mode_chords: str
    vel_mode_drums: str
    sections: list[dict] = field(default_factory=list)
    pan_spread: float = 0.0
    with_lead: bool = False  # any section carries a lead -> MidiOut 5th voice
    warnings: list[str] = field(default_factory=list)  # numbers moved to a limit
    perc_library: str | None = None  # grooves to look up by name; None: the bundled ones
    # Only a groove changes these:
    split_stems: bool = True        # each voice on its own channel
    block_chords: bool = False      # strike a chord as one event, at one velocity
    # The song's layers, resolved (see build_spec), and how they line up: they play
    # from the start of each pass through the song, ``pass_beats`` long, until it ends.
    layers: list[dict] = field(default_factory=list)
    pass_beats: float = 0.0
    layer_beats: float = 0.0        # how long a song of only layers lasts
    defaults: dict = field(default_factory=dict)  # what plays under a song of only layers


def _expand_form(raw: dict, rng: random.Random | None = None,
                 seconds_of: Callable[[str], float] | None = None) -> list[dict]:
    """A song's ``blocks`` + ``form`` as the flat list of sections one take plays.

    ``blocks`` names reusable section configs; ``form`` sequences them, by name or as
    ``{block_name: overrides}`` for one occurrence (a louder second chorus), and may
    set them going by a rule: ``times``, ``choose``, ``shuffle``, ``walk``
    (:mod:`musicgen.form`), drawn from ``rng``. Each section carries a default
    ``name``: the block's, with ``-2``, ``-3``, ... on repeat occurrences.
    ``seconds_of`` says how long a block lasts, for a walk that ends ``until`` a time.
    """
    form = raw.get("form")
    blocks = raw.get("blocks") or {}
    if not blocks:
        raise errors.InvalidSongError("Song file has 'form' but no 'blocks' to reference.")
    return form_rules.write_out(form, blocks, rng or random.Random(), _lay_over, seconds_of)


def form_as_sections(raw: dict) -> dict:
    """A song written with ``blocks`` and ``form``, written out as the ``sections`` it
    plays (:func:`_expand_form`), for an editor that knows only sections. Nothing
    else changes; a song without a form is returned as it is. Its own ``sections``,
    if it has both, are left out: the form is what plays.

    A form set going by a rule is returned as it is too: each take draws it again
    (:func:`played_sections` says what one take drew)."""
    if not raw.get("form"):
        return raw
    check_song(raw)  # a form written wrong says so in the song's way, before it's written out
    if form_rules.draws(raw["form"]):
        return raw
    rest = {key: value for key, value in raw.items() if key not in ("sections", "blocks", "form")}
    return {**rest, "sections": _expand_form(raw)}


def _extend_to_length(sections: list[dict], target_seconds: float,
                      next_pass: Callable[[], list[dict]] | None = None) -> list[dict]:
    """Loop the full section sequence (respecting each section's tempo, so
    beats->seconds varies per section) until `target_seconds` is reached,
    trimming the final repeat to land exactly on target.

    Uses only each section's beat *count* (via `_section_beats`, itself fed
    by the RNG-free `key_roots`), so it's safe to call once during
    `build_spec` without perturbing the chord-progression RNG stream.
    ``next_pass`` gives the sections of each pass after the first, for a form that
    draws a new one each time round.
    """
    if not sections or target_seconds <= 0:
        return sections

    out: list[dict] = []
    elapsed = 0.0
    loop_idx = 0
    while elapsed < target_seconds:
        progressed = False
        for sec in (next_pass() if next_pass and loop_idx > 0 else sections):
            remaining = target_seconds - elapsed
            if remaining <= 1e-9:
                break
            sec_beats = _beats(sec)
            sec_seconds = _section_seconds(sec, sec_beats)

            new_sec = copy.deepcopy(sec)
            if loop_idx > 0:
                new_sec["name"] = f"{sec['name']}-loop{loop_idx + 1}"

            if sec_seconds <= remaining + 1e-9:
                out.append(new_sec)
                elapsed += sec_seconds
                progressed = progressed or sec_seconds > 1e-9
            else:
                needed_beats = _beats_in(sec, remaining)
                if needed_beats <= 1e-6:
                    break
                new_sec["beats"] = needed_beats
                new_sec["path_beats"] = sec_beats  # its paths keep the line as written
                new_sec.pop("repeat", None)
                out.append(new_sec)
                elapsed = target_seconds
                progressed = True
                break
        loop_idx += 1
        if not progressed:
            break  # every section is zero-length at this tempo; avoid spinning
    return out


def resolve_defaults(raw: dict) -> dict:
    """A song's own song-level settings, complete: the engine defaults, under
    the song's ``feel``, under its written-out ``defaults``.

    A feel expands *between* the engine defaults and the explicit ones, so
    naming a feel never overrides written-out values.
    """
    if not isinstance(raw, dict):
        raise errors.InvalidSongError("Song file must be a mapping at the top level.")
    user_defaults = raw.get("defaults") or {}
    base = BASE_DEFAULTS
    if user_defaults.get("feel"):
        base = _deep_merge(base, feelmod.expand_feel(user_defaults["feel"]))
    defaults = _deep_merge(base, user_defaults)
    defaults["tempo"] = user_defaults.get(
        "tempo", int(raw.get("tempo", BASE_DEFAULTS["tempo"])))
    return defaults


def _resolve_section(sec: object, i: int, defaults: dict, no_perc: bool,
                     library: str | None = None) -> dict:
    """Section ``i`` as it plays: the song's defaults, under its feel, under its own
    settings. A section with a process and no length lasts one run of it."""
    if not isinstance(sec, dict):
        raise errors.InvalidSongError(f"Section #{i + 1} must be a mapping.")
    sec_base = defaults
    if sec.get("feel"):
        sec_base = _deep_merge(defaults, feelmod.expand_feel(sec["feel"]))
    merged = _lay_over(sec_base, sec)
    merged.setdefault("name", f"section{i + 1}")
    if not merged.get("keys"):
        raise errors.InvalidSongError(
            f"Section '{merged['name']}' is missing 'keys'.")
    process = merged.get("process")
    if process:
        _has_material(merged)
        if (merged.get("beats") is None and merged.get("repeat") is None
                and not (process["on"] == "keys" and is_path(merged["chord_length"]))):
            merged["beats"] = _process_beats(merged, library)
    if is_path(merged["chord_length"]) and merged.get("beats") is None:
        raise errors.InvalidSongError(
            f"Section '{merged['name']}': chord_length moves, so the section needs "
            "beats: how long it lasts, for the path to run across.")
    if merged.get("beats") is None and merged.get("repeat") is None:
        merged["repeat"] = 1  # default: one pass through the chart
    if no_perc:  # a transition is a drum fill and a crash
        merged |= {"perc": {}, "transition": None}
        if process and process["on"] == "drums":
            merged.pop("process")
    return merged


_MATERIAL = {"melody": "notes in its melody", "keys": "chords in its chart",
             "drums": "slots in its drum pattern"}


def _has_material(sec: dict, where: str | None = None) -> None:
    """Raise if a section's (or a layer step's) process acts on something it doesn't
    have. ``where`` names it in the message (default: the section)."""
    on = sec["process"]["on"]
    where = where or f"Section '{sec['name']}'"
    perc = sec.get("perc") or {}
    if on == "melody" and not str(sec.get("melody") or "").strip():
        raise errors.InvalidSongError(f"{where}: its process is on the melody, and it has none.")
    if on == "drums" and not (perc.get("main") or perc.get("main_key")):
        raise errors.InvalidSongError(
            f"{where}: its process is on the drums, and it has no main pattern.")
    if on == "drums" and perc.get("stages"):
        raise errors.InvalidSongError(
            f"{where}: its process changes the main drum pattern pass by pass, "
            "so it can't have stages as well.")


def _process_items(sec: dict, library: str | None = None) -> list:
    """What a section's process acts on: its melody's notes, its chart's chords
    (as written), or its main drum pattern's slots."""
    on = sec["process"]["on"]
    if on == "melody":
        return parse_melody(str(sec["melody"]))
    if on == "keys":
        return key_roots(sec["keys"])
    return plan_percussion(sec.get("perc") or {}, None, library).main


def _process_beats(sec: dict, library: str | None = None) -> float | None:
    """How long one run of a section's process lasts, in beats (None: no time)."""
    process = proc.Process.read(sec["process"])
    items = _process_items(sec, library)
    if process.on == "keys":
        _chords, beats = _keys_passes(items, process, _chord_beats(sec["chord_length"]))
        return beats or None
    passes = proc.timeline(process, items, (
        (lambda notes: sum(note.beats for note in notes)) if process.on == "melody"
        else (lambda pattern: sum(dur for dur, _hits in pattern))))
    return passes[-1][1] if passes else None


def _keys_passes(chart: list, process: proc.Process, chord_len: Value,
                 total: float | None = None) -> tuple[list, float]:
    """A chart written out pass by pass, for :func:`place_chords` to play straight
    through, and the beat it ends on: one run, or passes until ``total`` beats. A
    pass of ``beats`` ends with the chord that sounds across its end."""
    out: list = []
    when = 0.0
    passes = proc.figures(process, chart)
    if total is None:
        passes = itertools.islice(passes, proc.run_length(process, chart))
    for shown in passes:
        if total is not None and when >= total - 1e-9:
            break
        end = when + process.beats if process.beats is not None else math.inf
        for k in itertools.count():
            if (k >= len(shown) * process.times if process.beats is None
                    else when >= end - 1e-9):
                break
            out.append(shown[k % len(shown)])
            when += at(chord_len, when)
    return out, when


def _process_warnings(sections: list[dict], library: str | None) -> list[str]:
    """A warning for each process that starts past the end of its material."""
    out: list[str] = []
    for sec in sections:
        process = sec.get("process")
        if not process or process["kind"] == "rotate" or process.get("from", 1) <= 1:
            continue
        whole = len(_process_items(sec, library))
        if process["from"] > whole:
            warning = (f"Section '{sec['name']}': process from {process['from']} is past the "
                       f"{whole} {_MATERIAL[process['on']]}, so it starts whole.")
            if warning not in out:
                out.append(warning)
    return out


def _block_seconds(raw: dict, library: str | None = None) -> Callable[[str], float]:
    """How long each of a song's blocks lasts, in seconds, at the song's own tempo
    (a tempo from outside it changes how long the walk takes, not where it goes)."""
    defaults = resolve_defaults(raw)
    lasts: dict[str, float] = {}

    def seconds(name: str) -> float:
        if name not in lasts:
            sec = _resolve_section(dict(raw["blocks"][name], name=name), 0, defaults, False,
                                   library)
            lasts[name] = _section_seconds(sec, _beats(sec))
        return lasts[name]
    return seconds


def build_spec(raw: dict,
               vel_mode_chords: str = "human",
               vel_mode_drums: str = "human",
               overrides: dict | None = None,
               no_perc: bool = False,
               library: str | None = None,
               rng: random.Random | None = None) -> SongSpec:
    """Validate a raw song dict and resolve per-section configs (merged over
    the song's defaults).

    ``overrides`` is applied on top of the YAML defaults but below any
    per-section explicit values — so a section that hard-codes
    ``instrument: saw`` keeps its saw even when the caller overrides the
    default instrument. ``no_perc`` is the exception: it silences the drums of
    every section, whatever the section says. ``library`` is the percussion
    library that grooves are named from (default: the bundled one).

    A song may define sections directly (``sections: [...]``) or via a DRY
    ``blocks`` + ``form`` pair (define each section once, sequence by name;
    see :func:`_expand_form`). ``form`` wins if both are present. A form set going
    by a rule draws from a stream of its own, made from ``rng`` without drawing from
    it (:func:`_stream`): the same seed gives the same form, and a song whose form
    draws nothing plays as it did.

    A top-level ``length: {seconds: N}`` loops the whole section sequence
    (once fully resolved) until the arrangement reaches that real-world
    duration, trimming the final repeat to land exactly on target (see
    :func:`_extend_to_length`). A form that draws is drawn again for each pass.

    ``layers`` start again with each pass through the sections. A song of only
    layers lasts as long as its longest, or loops them to its ``length``.
    """
    raw, warnings = check_song(raw, library)
    seconds_of = _block_seconds(raw, library) if raw.get("form") else None
    written = (_expand_form(raw, _stream(rng, "form", "form"), seconds_of) if raw.get("form")
               else raw.get("sections"))
    written_defaults = raw.get("defaults") or {}  # as the file says, for its warnings
    raw = with_overrides(raw, overrides)
    defaults = resolve_defaults(raw)
    form_rng = _stream(rng, "form", "form")  # the same draws as `written`, then the next passes'
    sections_raw = _expand_form(raw, form_rng, seconds_of) if raw.get("form") else raw.get("sections")
    layers = _layers(raw.get("layers") or [], defaults, no_perc, alone=not sections_raw,
                     rng=rng, library=library)
    if not sections_raw and layers:
        sections_raw = []
    elif not (sections_raw and isinstance(sections_raw, list)):
        raise errors.InvalidSongError(
            "Song file needs a non-empty 'sections' list (or 'form' + "
            "'blocks', or 'layers').")

    sections = [_resolve_section(sec, i, defaults, no_perc, library)
                for i, sec in enumerate(sections_raw)]
    next_pass = None
    if raw.get("form") and form_rules.draws(raw["form"]):
        def next_pass() -> list[dict]:
            return [_resolve_section(sec, i, defaults, no_perc, library)
                    for i, sec in enumerate(_expand_form(raw, form_rng, seconds_of))]

    warnings += _settings_that_do_nothing(sections, written or [], written_defaults, library)
    warnings += _process_warnings(sections, library)
    target_seconds = (raw.get("length") or {}).get("seconds")
    tempo = float(defaults["tempo"])
    pass_beats = (sum(_beats(sec) for sec in sections) if sections
                  else max(layer["beats"] for layer in layers))
    layer_beats = 0.0 if sections else pass_beats
    if target_seconds:
        sections = _extend_to_length(sections, float(target_seconds), next_pass)
        layer_beats = 0.0 if sections else float(target_seconds) * tempo / 60.0
    elif (lasts := _seconds(sections) or layer_beats * 60.0 / tempo) > MAX_SECONDS + 1e-6:
        warnings.append(f"The song lasts {lasts:.0f} seconds, above the maximum: "
                        f"it stops at {MAX_SECONDS:g}.")
        sections = _extend_to_length(sections, MAX_SECONDS, next_pass)
        layer_beats = 0.0 if sections else MAX_SECONDS * tempo / 60.0

    return SongSpec(
        title=str(raw.get("title", "untitled")),
        tempo=defaults["tempo"],
        soundfont=raw.get("soundfont"),
        vel_mode_chords=vel_mode_chords,
        vel_mode_drums=vel_mode_drums,
        sections=sections,
        pan_spread=float(defaults.get("pan_spread", 0.0) or 0.0),
        with_lead=any(isinstance(s.get("lead"), dict) for s in sections),
        warnings=warnings,
        perc_library=library,
        layers=layers,
        pass_beats=pass_beats,
        layer_beats=layer_beats,
        defaults=defaults,
    )


def _layers(written: list[dict], defaults: dict, no_perc: bool, alone: bool,
            rng: random.Random | None = None, library: str | None = None) -> list[dict]:
    """A song's layers as they play: each step with its key, mode and
    ``melody_relative`` (its own, else its layer's), a melodic layer with its
    instrument (its own, else the song's), and a drum layer with ``instrument:
    None``. With ``no_perc``, a drum layer's steps are silences. A song of only
    layers gives them the key and mode of its ``defaults``.

    A layer's ``steps`` are written out as a form is (:func:`form_rules.write_out`),
    from its ``cells``, drawing from a stream of the layer's own: once a take. A step
    with a process and no ``beats`` lasts one run of it."""
    out = []
    tempo = float(defaults["tempo"])
    for layer in written:
        name = str(layer["name"])
        cells = layer.get("cells") or {}

        def seconds_of(cell: str, cells=cells) -> float:
            step = cells[cell]
            beats = step.get("beats")
            return float(beats if beats is not None else _process_beats(step, library) or 0.0) * 60.0 / tempo

        played = form_rules.write_out(layer["steps"], cells, _stream(rng, name, "steps"), _lay_over,
                                      seconds_of, form_rules.written_in_place(cells))
        drums = any(step.get("perc") for step in played)
        inherited = {key: layer.get(key, defaults.get(key) if alone else None)
                     for key in ("key", "mode", "melody_relative")}
        steps = []
        for i, step in enumerate(played):
            step = {**{k: v for k, v in inherited.items() if v is not None},
                    **{k: v for k, v in step.items() if v is not None and k != "name"}}
            if step.get("process"):
                _has_material(step, f"Layer '{name}', step {i + 1}")
                if step.get("beats") is None:
                    step["beats"] = _process_beats(step, library) or MIN_STEP
            if no_perc:
                step.pop("perc", None)
                if (step.get("process") or {}).get("on") == "drums":
                    step.pop("process")
            steps.append(step)
        out.append({"name": str(layer["name"]),
                    "instrument": None if drums else layer.get("instrument")
                    or defaults["instrument"],
                    "mix": layer.get("mix") or {},
                    "steps": steps,
                    "beats": sum(float(step["beats"]) for step in steps)})
    return out


_NO_FILLS = "without fill patterns to play (perc.interrupters)"


def _has_fills(plan: PercPlan) -> bool:
    return bool(plan.interrupters or any(stage.fills for stage in plan.stages or ()))


def _bass_idle(sec: dict, plan) -> str | None:
    """Why a section's bass settings can't change anything, if they can't."""
    if sec["voicing"] == "dense":
        return "while the voicing is dense"
    style = (sec.get("bass") or {}).get("style") or "follow"
    return f"while bass.style is {style}" if style in ("follow", "none") else None


def _step_idle(sec: dict, plan) -> str | None:
    locked = (sec.get("bass") or {}).get("lock_kick")
    return _bass_idle(sec, plan) or ("while bass.lock_kick is on" if locked else None)


def _lock_idle(sec: dict, plan) -> str | None:
    p = plan()
    drums = bool(p.main or p.stages)
    return _bass_idle(sec, plan) or (None if drums else "without drums (perc.main)")


# What a section's settings need before they change the music, as the groove's
# settings.Needs say it for a groove: (the setting's place, whether the section asks
# something of it, why it can't). ``plan()`` is the section's drums, parsed.
_IDLE: tuple[tuple[str, Callable[[dict], bool], Callable[[dict, Callable], str | None]], ...] = (
    ("perc.fill_rate", lambda sec: highest((sec.get("perc") or {}).get("fill_rate")) > 0.0,
     lambda sec, plan: None if _has_fills(plan()) else _NO_FILLS),
    ("transition.fill", lambda sec: bool((sec.get("transition") or {}).get("fill")),
     lambda sec, plan: None if _has_fills(plan()) else _NO_FILLS),
    ("chord_interrupters", lambda sec: bool(sec.get("chord_interrupters")),
     lambda sec, plan: None if highest(sec.get("chord_fill_rate")) > 0.0
     else "while chord_fill_rate is 0"),
    ("chord_fill_rate", lambda sec: highest(sec.get("chord_fill_rate")) > 0.0,
     lambda sec, plan: None if sec.get("chord_interrupters")
     else "without chord rhythms to play (chord_interrupters)"),
    ("satb", lambda sec: sec.get("satb") != BASE_DEFAULTS["satb"],
     lambda sec, plan: "while the voicing is dense" if sec["voicing"] == "dense" else None),
    ("bass.style", lambda sec: (sec.get("bass") or {}).get("style") != BASE_DEFAULTS["bass"]["style"],
     lambda sec, plan: "while the voicing is dense" if sec["voicing"] == "dense" else None),
    ("bass.step", lambda sec: (sec.get("bass") or {}).get("step") != BASE_DEFAULTS["bass"]["step"],
     _step_idle),
    ("bass.lock_kick", lambda sec: bool((sec.get("bass") or {}).get("lock_kick")), _lock_idle),
    ("repeat", lambda sec: sec.get("repeat") is not None,
     lambda sec, plan: "while beats is set" if sec.get("beats") is not None else None),
)


def _written(place: str, settings: dict) -> bool:
    """Whether ``settings``, as a song file writes them, set ``place``."""
    for name in place.split("."):
        if not isinstance(settings, dict) or name not in settings:
            return False
        settings = settings[name]
    return True


def _take_paths(settings: dict, place: str = "") -> dict:
    """The paths in ``settings`` (a song's ``defaults``), taken out of it, with any
    group they leave empty."""
    taken: dict = {}
    for key, value in list(settings.items()):
        where = f"{place}{key}"
        if isinstance(value, dict):
            inner = _take_paths(value, where + ".")
            if inner:
                taken[key] = inner
                if not value:
                    del settings[key]
        elif is_path(value) and (where in MOVING or where.startswith("mix.")):
            taken[key] = settings.pop(key)
    return taken


def with_overrides(raw: dict, overrides: dict | None) -> dict:
    """``raw`` with ``overrides`` (settings in a song's terms, the command line's or
    the rack's) written in: laid over its ``defaults``, a section's own value still
    winning, with ``voices`` and ``mix`` taken whole (a part left out is gone). A
    path (the rack's fill ramp) goes into each section instead, as ``defaults`` hold
    one value, and moves across each. A new tempo goes at the top, and scales every
    section's own tempo with it, so the song speeds up or slows down as a whole. A
    form is written out as its sections, unless it draws (:func:`form_rules.draws`):
    then its blocks and occurrences take what the sections would, and the rule stays.

    What :func:`build_spec` plays of ``raw`` with ``overrides``, it plays of this
    without them. ``raw`` itself isn't changed; with no overrides it is returned.
    """
    if not overrides:
        return raw
    drawn = form_rules.draws(raw.get("form")) and isinstance(raw.get("blocks"), dict)
    song = copy.deepcopy(raw if drawn else form_as_sections(raw))
    old_tempo = int(song.get("tempo", BASE_DEFAULTS["tempo"]))
    defaults = _lay_over(song.get("defaults") or {}, overrides)
    for key in ("voices", "mix"):
        if key in overrides:
            defaults[key] = copy.deepcopy(overrides[key])
    paths = _take_paths(defaults)
    if drawn:  # a form set going by a rule keeps it: the blocks take what sections would
        song["blocks"] = {name: _lay_over(paths, block) if paths and isinstance(block, dict) else block
                          for name, block in song["blocks"].items()}
        sections = list(song["blocks"].values()) + [s for _, s in form_rules.occurrences(song["form"])]
    else:
        sections = song.get("sections") if isinstance(song.get("sections"), list) else []
        if paths:
            song["sections"] = sections = [_lay_over(paths, sec) if isinstance(sec, dict) else sec
                                           for sec in sections]
    if "tempo" in overrides:
        song["tempo"] = defaults.pop("tempo")

        def scale(bpm) -> int:
            return clamp(_TEMPO, round(float(bpm) * song["tempo"] / old_tempo))

        for sec in sections if old_tempo > 0 else ():
            if isinstance(sec, dict) and "tempo" in sec:
                sec["tempo"] = (":".join(str(scale(end)) for end in ends(sec["tempo"]))
                                if is_path(sec["tempo"]) else scale(sec["tempo"]))
    if defaults:
        song["defaults"] = defaults
    else:
        song.pop("defaults", None)
    return song


def _settings_that_do_nothing(sections: list[dict], written: list, defaults: dict,
                              library: str | None) -> list[str]:
    """A warning for each setting the song writes where it can't change the music:
    one a section sets itself, or one under ``defaults`` that can't in any section
    it reaches. Each says why, and names the sections."""
    idle: dict[tuple[str, str], list[str]] = {}
    drum_map = None
    for place, asks, why in _IDLE:
        reached, quiet = [], []
        for sec, own in zip(sections, written):
            if not asks(sec):
                continue

            def plan(sec=sec):
                nonlocal drum_map
                drum_map = drum_map or load_drum_map_from(library)
                return plan_percussion(sec.get("perc") or {}, drum_map, library)
            reason = why(sec, plan)
            if _written(place, own):
                if reason:
                    idle.setdefault((place, reason), []).append(sec["name"])
            elif _written(place, defaults):
                reached.append(sec["name"])
                if reason:
                    quiet.append((reason, sec["name"]))
        if reached and len(quiet) == len(reached):  # the default plays nowhere
            for reason, name in quiet:
                idle.setdefault((place, reason), []).append(name)
    order = [sec["name"] for sec in sections]
    return [f"{place} does nothing {reason}, in section{'s' if len(names) > 1 else ''} "
            f"{', '.join(sorted(dict.fromkeys(names), key=order.index))}."
            for (place, reason), names in idle.items()]


_LOADER = None


def _song_loader():
    """PyYAML's safe loader read as YAML 1.2 reads numbers and true or false: no
    base-60 numbers (``1:30`` = 90), and ``on``, ``off``, ``yes`` and ``no`` are words."""
    global _LOADER
    if _LOADER is None:
        import re

        import yaml

        class SongLoader(yaml.SafeLoader):
            pass

        SongLoader.yaml_implicit_resolvers = {
            first: [(tag, regexp) for tag, regexp in resolvers
                    if tag not in ("tag:yaml.org,2002:int", "tag:yaml.org,2002:float",
                                   "tag:yaml.org,2002:bool")]
            for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()}
        SongLoader.add_implicit_resolver("tag:yaml.org,2002:int", re.compile(
            r"""^(?:[-+]?0b[0-1_]+|[-+]?0[0-7_]+|[-+]?(?:0|[1-9][0-9_]*)|[-+]?0x[0-9a-fA-F_]+)$""",
            re.X), list("-+0123456789"))
        SongLoader.add_implicit_resolver("tag:yaml.org,2002:float", re.compile(
            r"""^(?:[-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+][0-9]+)?|\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?
                |[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$""", re.X), list("-+0123456789."))
        SongLoader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(
            r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF"))
        _LOADER = SongLoader
    return _LOADER


def parse_song(text: str, name: str = "The song") -> object:
    """A song file's YAML ``text``, read but not checked (see :func:`build_spec`).
    Broken YAML is a :class:`errors.InvalidSongError` saying where.

    ``2:6`` unquoted is read as the text it looks like, a range or a path, as YAML 1.2
    reads it, not as the base-60 number (126) of YAML 1.1; and ``on`` (a process's
    material) is the word, not true."""
    import yaml
    try:
        return yaml.load(text, Loader=_song_loader())
    except yaml.YAMLError as exc:
        mark, problem = getattr(exc, "problem_mark", None), getattr(exc, "problem", None)
        where = f"line {mark.line + 1}, column {mark.column + 1}: {problem}" if mark else exc
        raise errors.InvalidSongError(f"{name} isn't valid YAML: {where}.") from exc


def load_spec(path: str,
              vel_mode_chords: str = "human",
              vel_mode_drums: str = "human",
              overrides: dict | None = None,
              no_perc: bool = False,
              library: str | None = None,
              rng: random.Random | None = None) -> SongSpec:
    """:func:`build_spec` for the song file at ``path``."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise errors.InvalidSongError(f"Can't read the song {path}: {exc.strerror}.") from exc
    except UnicodeDecodeError as exc:
        raise errors.InvalidSongError(f"The song {path} isn't a text file.") from exc
    return build_spec(parse_song(text, f"The song {path}"), vel_mode_chords,
                      vel_mode_drums, overrides, no_perc, library, rng)


def _pocket_offsets(cfg, drum_map: dict[str, int] | None = None) -> dict[int, float]:
    """Normalize a section's `perc.pocket` to {midi_note: delay_beats}.

    Accepts the YAML mapping form ({c: 0.03}) or the CLI spec string
    ("c:0.03,d:0.02" — how --perc-pocket arrives via song overrides)."""
    if isinstance(cfg, str):
        return parse_pocket_spec(cfg, drum_map=drum_map)
    drum_map = drum_map or get_drum_map()
    out: dict[int, float] = {}
    for letter, beats in dict(cfg).items():
        key = str(letter).lower()
        if key not in drum_map:
            raise errors.InvalidDrumLetterError(
                f"Unknown drum letter '{letter}' in perc.pocket")
        val = float(beats)
        if val < 0.0:
            raise errors.SpecError(f"perc.pocket delay must be >=0 for '{letter}'")
        out[drum_map[key]] = val
    return out


def _parse_transition_fill(val) -> float:
    """Fill length in beats, from a number (`4`, `1.5`) or a `"4beats"` string."""
    if isinstance(val, (int, float)):
        return float(val)
    return float(str(val).strip().lower().removesuffix("s").removesuffix("beat").strip())


def _section_beats(sec: dict, seq_len: int, chord_len: float) -> float:
    """Length of a section in beats, from `beats` (preferred) or `repeat`."""
    if sec.get("beats") is not None:
        return float(sec["beats"])
    natural = seq_len * chord_len
    return float(sec.get("repeat", 1)) * natural


def _drums(sec: dict, drum_map: dict[str, int] | None, library: str | None,
           span: float = 0.0) -> Drums:
    """A section's ``perc`` (and its transition's fill), parsed.
    ``dynamics.intensity`` scales how often fills come; how hard things are
    struck is handled when rendering (:func:`intensity_lookup`). ``span`` is
    the section's length as written, for the rates that move."""
    perc = sec.get("perc") or {}
    plan = plan_percussion(perc, drum_map, library)
    intensity = _moving((sec.get("dynamics") or {}).get("intensity", 1.0), span)

    def scaled(rate) -> Value:
        rate = _moving(rate, span)
        if isinstance(rate, float) and isinstance(intensity, float):
            return max(0.0, min(1.0, rate * intensity))
        return Scaled(rate, intensity)

    ghost_rate = _moving(perc.get("ghost_rate", 0.0), span)
    pocket = perc.get("pocket")
    fill = (sec.get("transition") or {}).get("fill")
    return Drums(
        main=plan.main,
        fills=plan.interrupters,
        fill_rate=scaled(perc.get("fill_rate", 0.0)),
        stages=plan.stages,
        ghost_rate=ghost_rate,
        ghost_note=(drum_note(str(perc.get("ghost_note", "c")), drum_map)
                    if max(at(ghost_rate, 0.0), at(ghost_rate, span)) > 0.0 else 38),
        pocket=_pocket_offsets(pocket, drum_map) if pocket else {},
        closing_fill=_parse_transition_fill(fill) if fill else 0.0)


def _lead(config, span: float = 0.0) -> Lead | None:
    if not isinstance(config, dict):
        return None
    given = {**LEAD_DEFAULTS, **{k: v for k, v in config.items() if v is not None}}
    return Lead(program=resolve_instrument(str(given["instrument"])),
                motif=config.get("motif"),
                density=_moving(given["density"], span),
                rests=_moving(given["rests"], span),
                register=str(given["register"]))


def _progression(sec: dict, rng) -> list[ChordDef]:
    """The section's chords, for :func:`lanes.build_section` to cycle. Bare roots
    (``C``, no recipe) choose a chord family each time they come round, so their
    chart is written out for every pass. A groove brings its own."""
    if "progression" in sec:
        return sec["progression"]
    roots = key_roots(sec["keys"])
    process = sec.get("process")
    if process and process["on"] == "keys":  # one pass of the chart, changed pass by pass
        chart = build_progression(roots, sec["chords"], sec["chords_order"],
                                  max_chords=len(roots), rng=rng)
        return _keys_passes(chart, proc.Process.read(process),
                            _moving(sec["chord_length"], _span(sec), _chord_beats),
                            _beats(sec))[0]
    passes = 1
    if any(":" not in root for root in roots):
        beats = _beats(sec)
        chord_len = _moving(sec["chord_length"], _span(sec), _chord_beats)
        if isinstance(chord_len, Ramp):  # as many as fit, each as long as it is where it starts
            struck, when = 0, 0.0
            while when < beats - 1e-9:
                struck, when = struck + 1, when + chord_len.at(when)
            passes = max(1, math.ceil(struck / len(roots)))
        else:
            passes = max(1, math.ceil(beats / (len(roots) * chord_len) - 1e-9))
    return build_progression(roots, sec["chords"], sec["chords_order"],
                             max_chords=passes * len(roots), rng=rng)


def _section(sec: dict, spec: SongSpec, drum_map: dict[str, int] | None, rng) -> Section:
    """A resolved section config as what the lanes build from. Chooses the
    chords for its bare roots, so it draws from ``rng``."""
    span = _span(sec)
    seq_len = len(key_roots(sec["keys"]))
    chords = _progression(sec, rng)
    motifs = sec["chord_interrupters"]
    bass, counterpoint = sec["bass"], sec["counterpoint"]
    melody = str(sec.get("melody") or "").strip()
    return Section(
        beats=_beats(sec),
        chords=chords,
        chord_len=_moving(sec["chord_length"], span, _chord_beats),
        chart_len=seq_len,
        chord_motifs=parse_chord_interrupters(motifs) if motifs else None,
        chord_fill_rate=_moving(sec["chord_fill_rate"], span),
        satb_style=sec["satb"],
        dense=sec["voicing"] == "dense",
        split_stems=spec.split_stems,
        block_chords=spec.block_chords,
        bass_style=bass["style"],
        bass_step=_moving(bass["step"], span),
        bass_lock_kick=bool(bass.get("lock_kick")),
        counterpoint_step=_moving(counterpoint["step"], span),
        suspension_prob=_moving(counterpoint["suspension_prob"], span),
        anticipation_prob=_moving(counterpoint["anticipation_prob"], span),
        drums=_drums(sec, drum_map, spec.perc_library, span),
        key=str(sec["key"]) if sec.get("key") else None,
        mode=sec.get("mode"),
        melody=Melody(melody, sec.get("melody_relative", "key")) if melody else None,
        lead=_lead(sec.get("lead"), span),
        process=proc.Process.read(sec["process"]) if sec.get("process") else None,
        pedal=sec["pedal"])


def played_sections(spec: SongSpec) -> list[dict]:
    """The sections a take plays, in order, as ``{name, beats, keys}``: the form it
    drew, if it was set going by a rule, and each pass of a song that loops."""
    return [{"name": str(sec["name"]), "beats": _beats(sec), "keys": str(sec["keys"])}
            for sec in spec.sections]


def song_seconds(spec: SongSpec) -> float:
    """How long the song plays, from its sections' lengths and tempos (or a song
    of only layers, from theirs), without building it."""
    return _seconds(spec.sections) or spec.layer_beats * 60.0 / spec.tempo


def _seconds(sections: list[dict]) -> float:
    return sum(_section_seconds(sec, _beats(sec)) for sec in sections)


def _beats(sec: dict) -> float:
    return _section_beats(sec, len(key_roots(sec["keys"])), _chord_beats(
        ends(sec["chord_length"])[0] if is_path(sec["chord_length"]) else sec["chord_length"]))


def _span(sec: dict) -> float:
    """The beats a section's paths run across: its length as written, even where
    ``length`` cuts it short."""
    return float(sec.get("path_beats") or _beats(sec))


def _moving(value, span: float, convert: Callable[[object], float] = number) -> Value:
    """A section's setting as it plays: a number, or from a path a :class:`Ramp`
    across ``span`` beats. ``convert`` reads each value."""
    if is_path(value):
        start, end = ends(value)
        return Ramp(convert(start), convert(end), span)
    return convert(value)


def _chord_beats(value) -> float:
    """A chord length, as a note's letter or a number of beats (``"2/3"`` too), in beats."""
    return DUR_MAP[value] if value in DUR_MAP else number(value)


# How often a moving tempo is written into the tempo map, in beats.
TEMPO_STEP = 0.25


def _tempo_steps(sec: dict, beats: float) -> list[tuple[float, float]]:
    """(beat from the section's start, bpm) of each tempo a section plays for
    ``beats``: one, or while its tempo moves, one every :data:`TEMPO_STEP`."""
    tempo = _moving(sec["tempo"], _span(sec))
    if not isinstance(tempo, Ramp):
        return [(0.0, tempo)]
    return [(k * TEMPO_STEP, tempo.at(k * TEMPO_STEP))
            for k in range(max(1, math.ceil(beats / TEMPO_STEP - 1e-9)))]


def _section_seconds(sec: dict, beats: float) -> float:
    """How long a section lasts for ``beats``, as its tempo map plays it."""
    steps = _tempo_steps(sec, beats)
    return sum((min(nxt, beats) - when) * 60.0 / bpm if bpm > 0 else 0.0
               for (when, bpm), nxt in zip(steps, [w for w, _ in steps[1:]] + [beats]))


def _beats_in(sec: dict, seconds: float) -> float:
    """How many beats of a section fill ``seconds``, as its tempo map plays it."""
    steps = _tempo_steps(sec, _beats(sec))
    for (when, bpm), nxt in zip(steps, [w for w, _ in steps[1:]] + [math.inf]):
        lasts = (nxt - when) * 60.0 / bpm
        if seconds <= lasts + 1e-12 or nxt == math.inf:
            return max(0.0, when + seconds * bpm / 60.0)
        seconds -= lasts
    return 0.0


def build_events(spec: SongSpec, rng=None,
                 drum_map: dict[str, int] | None = None) -> tuple[list, float]:
    """Build the full, time-sorted event stream for the arrangement.

    Every section states its tempo, programs and mix at its first beat; what it
    plays comes from :func:`lanes.build_section`, its voices leading on from the
    section before. Returns (events, total_beats).

    ``rng`` (random.Random-like) and ``drum_map`` may be injected for
    hermetic, concurrency-safe rendering; they default to the global
    ``random`` module and the process-global active drum map.

    The layers follow, each from a source of its own (:func:`_stream`), so they
    leave ``rng``'s draws as they were.
    """
    streams = {layer["name"]: _stream(rng, layer["name"]) for layer in spec.layers}
    events: list[Event] = []
    start = 0.0
    voices = VoiceLeading()
    under = []

    for sec_idx, sec in enumerate(spec.sections):
        section = _section(sec, spec, drum_map, rng)
        if is_path(sec["tempo"]):
            events += [Tempo(start + when, bpm) for when, bpm in _tempo_steps(sec, section.beats)]
        else:
            events.append(Tempo(start, int(sec["tempo"])))
        programs = sec.get("voices") or {}
        events += [Program(start, voice,
                           resolve_instrument(str(programs.get(voice, sec["instrument"]))))
                   for voice in (VOICE_ORDER if spec.split_stems else ("ensemble",))]

        # per-section mix/FX: spatial/level dynamics without swapping soundfonts
        # or re-authoring the whole song's pan_spread.
        events += _mix_events(sec, start, section.beats, _span(sec))

        played, voices = build_section(section, start, voices, rng)
        if sec["pedal"] == "held" and sec_idx and spec.sections[sec_idx - 1]["pedal"] == "held":
            # the one before held it too: it stays down across the join
            events, played = _without_pedal_at(events, start), _without_pedal_at(played, start)
        events += played
        under.append((start, start + section.beats, section))
        start += section.beats

        # a transition's crash lands on the next section's downbeat
        is_last = sec_idx == len(spec.sections) - 1
        if (sec.get("transition") or {}).get("crash") and not is_last:
            crash = (drum_map or get_drum_map()).get("j", 49)
            events.append(DrumHits(start, 0.0, (PercHit(note=crash),)))

    if not spec.sections:  # a song of only layers
        start = spec.layer_beats
        events.append(Tempo(0.0, int(spec.tempo)))
        events += _mix_events(spec.defaults, 0.0)
    each = spec.pass_beats if spec.pass_beats > 0 else start
    for written in spec.layers:
        layer = _layer(written, drum_map, spec.perc_library)
        passes = math.ceil(start / each - 1e-9) if each else 0
        for when in (n * each for n in range(passes)):
            events += build_layer(layer, when, min(when + each, start), under,
                                  streams[layer.name])

    if spec.sections and spec.sections[-1]["pedal"] != "off":
        events, start = _pedal_rings_on(events, start, spec.sections[-1])
    return sort_events(events), start


# How long a pedal held to the end keeps the last notes sounding before it comes up, in
# seconds: what a render already lets the room ring after a take's last note (FluidSynth
# writes about 2.1 seconds past a MIDI file's end, measured December 31, 2026).
PEDAL_RING = 2.0


def _without_pedal_at(events: list[Event], when: float) -> list[Event]:
    return [ev for ev in events
            if not (isinstance(ev, Control) and ev.control == SUSTAIN and abs(ev.when - when) < 1e-9)]


def _pedal_rings_on(events: list[Event], end: float, last: dict) -> tuple[list[Event], float]:
    """``events`` with the pedal coming up :data:`PEDAL_RING` seconds after the song's
    last beat, at the last section's closing tempo, and the song ending there."""
    tempo = _moving(last["tempo"], _span(last))
    bpm = tempo.at(_beats(last)) if isinstance(tempo, Ramp) else float(tempo)
    later = end + PEDAL_RING * bpm / 60.0
    lifts = [ev for ev in events if isinstance(ev, Control) and ev.control == SUSTAIN
             and abs(ev.when - end) < 1e-9]
    if not lifts:  # its last chord was too short to press under
        return events, end
    return [*_without_pedal_at(events, end), *(replace(ev, when=later) for ev in lifts)], later


def _stream(rng, name: str, purpose: str = "notes") -> random.Random:
    """A random source of a layer's own, for its ``purpose``: made from where
    ``rng`` is now (so from the seed) and the layer's name, without drawing from
    ``rng``. Adding, removing or reordering a layer then changes no other part."""
    state = (rng or random).getstate()
    return random.Random(hashlib.sha256(repr((state, purpose, name)).encode()).hexdigest())


def _layer(written: dict, drum_map: dict[str, int] | None, library: str | None) -> Layer:
    """A layer as :func:`_layers` resolved it, parsed for :func:`lanes.build_layer`."""
    steps = []
    for step in written["steps"]:
        melody = str(step.get("melody") or "").strip()
        steps.append(LayerStep(
            beats=float(step["beats"]),
            melody=Melody(melody, step.get("melody_relative") or "key") if melody else None,
            drums=_drums(step, drum_map, library) if step.get("perc") else None,
            key=str(step["key"]) if step.get("key") else None,
            mode=step.get("mode"),
            process=proc.Process.read(step["process"]) if step.get("process") else None))
    instrument = written["instrument"]
    return Layer(
        name=written["name"], steps=tuple(steps),
        program=None if instrument is None else resolve_instrument(str(instrument)),
        mix=tuple((MIX_CONTROLS[send], int(value))
                  for send, value in written["mix"].items()))


def _mix_events(sec: dict, when: float, beats: float = 0.0, span: float = 0.0) -> list[Event]:
    """A section's ``mix``: volume (CC7), pan (CC10), reverb (CC91) and chorus
    (CC93), per voice or "drums", at ``when``. A send that moves (a path, across
    ``span`` beats) sends each whole number it passes, for the section's ``beats``."""
    events: list[Event] = []
    for target, fx in (sec.get("mix") or {}).items():
        for key, control in MIX_CONTROLS.items():
            if key not in (fx or {}):
                continue
            if is_path(fx[key]):
                events += _moving_send(when, target, control, _moving(fx[key], span), beats)
            else:
                events.append(Control(when, target, control, int(fx[key])))
    return events


def _moving_send(when: float, target: str, control: int, ramp: Ramp,
                 beats: float) -> list[Event]:
    """A send on its way from ``ramp.start`` to ``ramp.end``: where it starts, then a
    control change at the beat it reaches each next whole number (rounded), up to
    ``beats``."""
    def whole(x: float) -> int:
        return math.floor(x + 0.5)

    events: list[Event] = [Control(when, target, control, whole(ramp.start), moving=True)]
    first, last = whole(ramp.start), whole(ramp.end)
    rise = 1 if last > first else -1
    for value in range(first + rise, last + rise, rise):
        at_beat = ramp.beats * ((value - 0.5 * rise) - ramp.start) / (ramp.end - ramp.start)
        if 0.0 < at_beat < beats:
            events.append(Control(when + at_beat, target, control, value, moving=True))
    return events


def _by_section(spec: SongSpec, value: Callable[[dict], float]) -> Callable[[float], float]:
    """A ``when_beats -> value`` function: ``value`` of the section playing then.

    Computed from section *lengths* only (chord count, not the progression's
    randomly-picked content) so it can be called alongside `build_events` on
    the same spec without perturbing the RNG stream.
    """
    stops: list[float] = []
    starts: list[float] = []
    cursor = 0.0
    for sec in spec.sections:
        starts.append(cursor)
        cursor += _beats(sec)
        stops.append(cursor - 1e-9)
    values = [_moving(value(sec), _span(sec)) for sec in spec.sections]
    if not values:  # a song of only layers
        values, starts = [float(value(spec.defaults))], [0.0]

    def lookup(when: float) -> float:
        i = min(bisect_right(stops, when), len(values) - 1)
        return at(values[i], when - starts[i])
    return lookup


def intensity_lookup(spec: SongSpec) -> Callable[[float], float]:
    """How hard to strike at a beat: its section's ``dynamics.intensity``, for
    `render_events`'s ``intensity_at``."""
    return _by_section(spec, lambda sec: (sec.get("dynamics") or {}).get("intensity", 1.0))


def swing_lookup(spec: SongSpec) -> Callable[[float], float]:
    """How much a beat swings: its section's ``swing``, for `render_events`'s
    ``swing_at``. A section that starts mid-beat swings from its first whole beat."""
    return _by_section(spec, lambda sec: sec.get("swing") or 0.0)


def build_midi(spec: SongSpec, rng=None,
               drum_map: dict[str, int] | None = None) -> MidiOut:
    """Render the piece in memory. ``rng``/``drum_map`` inject the randomness
    source and drum map for hermetic rendering (see :func:`build_events`)."""
    touch = {layer["name"]: _stream(rng, layer["name"], "touch") for layer in spec.layers}
    events, total = build_events(spec, rng=rng, drum_map=drum_map)
    midi = MidiOut(spec.tempo, None,
                   vel_mode_chords=spec.vel_mode_chords,
                   vel_mode_drums=spec.vel_mode_drums,
                   split_stems=spec.split_stems,
                   pan_spread=spec.pan_spread,
                   with_lead=spec.with_lead,
                   rng=rng,
                   layers=[(layer["name"], layer["instrument"] is None)
                           for layer in spec.layers],
                   part_rngs=touch)
    render_events(midi, events, intensity_at=intensity_lookup(spec),
                  swing_at=swing_lookup(spec))
    midi.flush_to_end(total)
    return midi


def render(spec: SongSpec, out_path: str, stems: bool = False, rng=None,
           drum_map: dict[str, int] | None = None) -> list[str]:
    """:func:`build_midi`, written to a file at ``out_path``.

    ``stems=True`` also writes each voice and the drums as their own MIDI files
    alongside it (see ``MidiOut.write_stems``), for mixing externally. Returns the
    files written, ``out_path`` first.
    """
    midi = build_midi(spec, rng=rng, drum_map=drum_map)
    midi.save(out_path)
    return [out_path, *(midi.write_stems(out_path) if stems else [])]
