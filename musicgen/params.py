# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The generation parameters: what a spec can say, and how it is resolved.

One definition serves every front end. :func:`build_parser` is the full
parameter set (the CLI parses ``argv`` with it; the web API introspects it
to build its schema and coerces specs through it). The helpers here resolve
a parsed spec before rendering — ``--vamp`` expansion, the shared guardrails
(:func:`apply_arg_normalization`), song-arrangement overrides, key presets —
and take an ``is_set(dest)`` predicate so each front end decides what counts
as explicitly set (CLI: the flag is in ``argv``; API: the key is in the spec).
"""
from __future__ import annotations

import argparse
import json
import sys
import threading

from musicgen.errors import InvalidPresetError, SpecError
from musicgen.ground import HOME
from musicgen.notes import DUR_MAP
from musicgen.paths import LIBRARY_DIR
from musicgen.voicing import BASS_STYLES

__all__ = [
    "KEY_PRESETS_PATH",
    "load_key_presets", "resolve_keys_preset", "build_parser", "apply_vamp",
    "cli_set_predicate", "apply_arg_normalization", "song_overrides_from_args",
    "args_from_song_defaults",
]

KEY_PRESETS_PATH = LIBRARY_DIR / "keys_presets.json"

_KEY_PRESETS_CACHE: dict[str, list[str]] | None = None
_KEY_PRESETS_LOCK = threading.Lock()


def load_key_presets(force_reload: bool = False) -> dict[str, list[str]]:
    """Load key presets from library/keys_presets.json (cached, thread-safe)."""

    global _KEY_PRESETS_CACHE
    with _KEY_PRESETS_LOCK:
        if _KEY_PRESETS_CACHE is not None and not force_reload:
            return _KEY_PRESETS_CACHE

    if not KEY_PRESETS_PATH.exists():
        with _KEY_PRESETS_LOCK:
            _KEY_PRESETS_CACHE = {}
            return _KEY_PRESETS_CACHE

    try:
        with open(KEY_PRESETS_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"Failed to load key presets: {exc}") from exc

    presets_raw = data.get("presets", {})
    out: dict[str, list[str]] = {}
    if isinstance(presets_raw, dict):
        for name, payload in presets_raw.items():
            if not isinstance(name, str):
                continue
            seq: list[str] | None = None
            if isinstance(payload, dict):
                if 'keys' in payload:
                    raw_seq = payload.get('keys')
                    if isinstance(raw_seq, list):
                        seq = raw_seq
                elif 'blocks' in payload:
                    blocks = payload.get('blocks')
                    if isinstance(blocks, list):
                        flattened: list[str] = []
                        for block in blocks:
                            if isinstance(block, dict):
                                sequence = block.get('sequence')
                                repeat = block.get('repeat', 1)
                            else:
                                sequence = block
                                repeat = 1
                            if not isinstance(sequence, list):
                                continue
                            cleaned_seq = [str(item).strip() for item in sequence if isinstance(item, str) and item.strip()]
                            if not cleaned_seq:
                                continue
                            repeat = int(repeat) if isinstance(repeat, (int, float)) else 1
                            repeat = max(1, repeat)
                            flattened.extend(cleaned_seq * repeat)
                        if flattened:
                            seq = flattened
                else:
                    # fallback to preview if provided
                    raw_seq = payload.get('preview')
                    if isinstance(raw_seq, list):
                        seq = raw_seq
            else:
                if isinstance(payload, list):
                    seq = payload
            if not seq:
                continue
            cleaned = [item.strip() for item in seq if isinstance(item, str) and item.strip()]
            if cleaned:
                out[name] = cleaned

    with _KEY_PRESETS_LOCK:
        _KEY_PRESETS_CACHE = out
    return out


def resolve_keys_preset(args) -> str | None:
    """Expand ``--keys-preset NAME`` into ``args.keys`` in place; return the
    preset name used (``None`` when no preset was asked for). Raises
    :class:`errors.InvalidPresetError` for an unknown name."""
    name = getattr(args, "keys_preset", None)
    if not name:
        return None
    preset = load_key_presets().get(name)
    if not preset:
        raise InvalidPresetError(f"Unknown keys preset '{name}'")
    args.keys = ",".join(preset)
    return name


def build_parser() -> argparse.ArgumentParser:
    """Construct the full CLI parser.

    Extracted from ``main`` so the web API can introspect every flag (its type,
    choices, default, help) and render a control for each — the UI schema is
    generated from this, never hand-mirrored.
    """
    ap = argparse.ArgumentParser(
        description=
        "Harmony + Percussion generator (independent parts, SATB, interrupters)."
    )
    ap.add_argument(
        "--song",
        type=str,
        default=None,
        help="Path to a YAML song file (arrangement of sections). When set, "
        "section-based rendering is used and most other flags are ignored.")
    ap.add_argument(
        "--keys",
        type=str,
        default=None,
        help="Comma list of keys/chords (e.g. 'C::maj7,F::maj7,G::13'), "
        "cycled to fill the piece. Without it the home chord "
        f"({HOME.keys}) is held. Ignored if --random-roots is set.")
    ap.add_argument(
        "--random-roots",
        action="store_true",
        help="Shuffle a circle-of-fifths for the chord roots each run, "
        "ignoring --keys. Loops to fill the piece.")
    ap.add_argument(
        "--full-progression",
        action="store_true",
        help="Play the --keys chart through once with no looping/repeats, "
        "instead of cycling it (with --random-roots: one shuffled "
        "circle-of-fifths walk).")
    ap.add_argument("--keys-preset",
                    type=str,
                    default=None,
                    help="Name of preset from library/keys_presets.json")
    ap.add_argument(
        "--vamp",
        type=str,
        default=None,
        metavar="CHORDS",
        help="Hold a chord (or a short vamp) literally, e.g. --vamp C::maj7: "
        "the home with these chords, the same voicing on every hit and "
        "nothing added. Other flags still apply (e.g. add --perc-main ... "
        "for drums). Not combinable with --song, --keys, "
        "--random-roots, --full-progression or --keys-preset.")
    ap.add_argument("--chords",
                    nargs="+",
                    default=["triads"],
                    choices=[
                        "chromatic-mediants", "extended-chords", "triads",
                        "sevenths", "ninths", "quartal", "sus", "add6",
                        "lyd-dom"
                    ],
                    help="Chord families to use.")
    ap.add_argument("--chords-order",
                    choices=["random", "roundrobin"],
                    default="random",
                    help="How to pick among multiple chord families each step.")
    ap.add_argument(
        "--instrument",
        type=str,
        default=HOME.instrument,
        help="GM program: name alias (e.g., 'strings', 'flute') or 0–127")
    ap.add_argument(
        "--voice-instrument",
        action="append",
        default=[],
        metavar="VOICE=NAME",
        help="Per-voice instrument override, e.g. --voice-instrument bass=bass "
        "(repeatable). Voices: soprano, alto, tenor, bass. Voices not set use "
        "--instrument. Requires split stems (the default).")
    ap.add_argument(
        "--bass-style",
        choices=list(BASS_STYLES),
        default=HOME.bass_style,
        help="Bass line generator: 'follow' (bass tracks the SATB voicing), "
        "'none' (no bass voice at all — in SATB voicing that drops the "
        "chord's lowest voice, usually its root), or an independent line: root, "
        "octaves, fifths, walking, arp. Requires split stems.")
    ap.add_argument(
        "--bass-step",
        type=float,
        default=0.5,
        help="Subdivision (in beats) for the bass line when --bass-style is not "
        "'follow' (0.5 = eighths, 1.0 = quarters).")
    ap.add_argument(
        "--bass-lock-kick",
        action="store_true",
        help="Lock the independent bass line's timing to the drum pattern's "
        "kick hits instead of the even --bass-step subdivision (pitch pattern "
        "is unchanged). Requires --bass-style other than 'follow'/'none'.")
    ap.add_argument("--bpm", type=int, default=HOME.bpm)
    ap.add_argument("--chord-length",
                    dest="chord_len",
                    choices=list(DUR_MAP.keys()),
                    default=HOME.chord_len)
    ap.add_argument("--chord-interrupters",
                    nargs="*",
                    default=[],
                    help='Motifs like "ec,er,sc" (multiple allowed)')
    ap.add_argument("--satb-style",
                    choices=["block", "static", "counterpoint", "arpeggio"],
                    default=HOME.satb_style,
                    help="Voicing style for SATB harmony: static (the default: "
                    "voice-leads between chords and holds the voicing across an "
                    "unchanged chord), block (also re-voices a repeated chord "
                    "each hit), or counterpoint/arpeggio lines.")
    ap.add_argument(
        "--voicing",
        choices=["satb", "dense"],
        default=HOME.voicing,
        help="satb = 4-voice voicing (default). dense = sound EVERY chord tone "
        "spread across the register (full 11ths/13ths, quartal, clusters, "
        "mystic/messiaen) on one timbre — for rich, colorful harmony.")
    ap.add_argument("--counterpoint-step",
                    type=float,
                    default=0.5,
                    help="Subdivision length in beats when using counterpoint SATB style.")
    ap.add_argument(
        "--counterpoint-suspension-prob",
        type=float,
        default=0.3,
        help=
        "Probability per voice that a chord change introduces a suspension (0–1)."
    )
    ap.add_argument(
        "--counterpoint-anticipation-prob",
        type=float,
        default=0.25,
        help=
        "Probability per voice that a chord change introduces an anticipation (0–1)."
    )

    # Percussion args (either explicit patterns or library lookups)
    ap.add_argument("--perc-main",
                    type=str,
                    default=None,
                    help='Pattern like "qk,eh,esh,er". Default: no drums.')
    ap.add_argument("--no-perc",
                    action="store_true",
                    help="Silence percussion entirely (same as --perc-main '').")
    ap.add_argument("--perc-interrupters",
                    nargs="*",
                    default=None,
                    help='Motifs like "sh,sh,skh,sh" ...')
    ap.add_argument("--perc-lib", type=str, default=None)
    ap.add_argument("--perc-main-key", type=str, default=None)
    ap.add_argument("--perc-interrupter-keys",
                    dest="perc_intr_keys",
                    nargs="*",
                    default=None,
                    help="Percussion-library groove keys whose fills join the "
                         "interrupters (e.g. funk:4/4:med)")
    ap.add_argument("--perc-stages",
                    nargs="*",
                    default=None,
                    help=(
                        "Sequential percussion stages like "
                        "'16:sh,sh,skh,sh|qk,er,qs,er' or '@grooveA'."))
    ap.add_argument("--perc-fill-curve",
                    type=str,
                    default=None,
                    help="Linear fill-rate ramp 'start:end' (0-1) applied across perc stages.")
    ap.add_argument(
        "--perc-ghost-rate",
        type=float,
        default=0.0,
        help="0-1. Probability of filling an empty drum slot with a "
        "low-velocity ghost note (default: snare). Default=0.0 (off).")
    ap.add_argument(
        "--perc-ghost-note",
        type=str,
        default="c",
        help="Drum-map letter for the ghost note (default 'c' = snare).")
    ap.add_argument(
        "--perc-pocket",
        type=str,
        default=None,
        help="Lay drums back in the pocket: 'letter:beats[,letter:beats...]' "
        "delays every hit of those drums, e.g. 'c:0.03' for a laid-back "
        "snare. Delay-only; applied after the pattern is built.")
    ap.add_argument(
        "--perc-fill-rate",
        type=float,
        default=HOME.perc_fill_rate,
        help=
        "0–1. Probability a *percussion* interrupter replaces the main pattern. "
        f"Default={HOME.perc_fill_rate:.2f}."
    )
    ap.set_defaults(split_stems=True)
    ap.add_argument("--velocity-mode-chords",
                    choices=["uniform", "random", "human"],
                    default="uniform",
                    help="Chord velocity behaviour: uniform, random, or humanised")
    ap.add_argument("--velocity-mode-drums",
                    choices=["uniform", "random", "human"],
                    default="uniform",
                    help="Drum velocity behaviour: uniform, random, or humanised")
    ap.add_argument(
        "--chord-fill-rate",
        type=float,
        default=HOME.chord_fill_rate,
        help=
        "0–1. Probability a *chord* interrupter replaces the straight chord slice. "
        f"Default={HOME.chord_fill_rate:.2f}."
    )
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--out", type=str, default="out")
    ap.add_argument("--overwrite",
                    action="store_true",
                    help="Silence the warning when the output MIDI path "
                         "already exists (it is overwritten either way).")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--sf2", required=False, help="Path to SoundFont (.sf2)")
    ap.add_argument("--no-play",
                    action="store_true",
                    help="Generate MIDI only; do not launch FluidSynth.")
    ap.add_argument("--split-stems",
                    dest="split_stems",
                    action="store_true",
                    help="Write SATB voices to separate MIDI tracks/channels (default).")
    ap.add_argument("--no-split-stems",
                    dest="split_stems",
                    action="store_false",
                    help="Merge SATB voices into a single MIDI track.")
    ap.add_argument(
        "--swing",
        type=float,
        default=0.0,
        help="0–0.75. Off-beat swing: delays the 'and' of each beat "
             "(0=straight eighths, 0.5=triplet swing). Default=0.0.")
    ap.add_argument(
        "--pan-spread",
        dest="pan_spread",
        type=float,
        default=0.0,
        help="0–1. Stereo width of the SATB voices across the field "
             "(0=centred/mono, 1=widest). Needs split stems. Default=0.0.")
    ap.add_argument(
        "--stems",
        action="store_true",
        help="Also write each voice + drums as its own standalone MIDI file "
             "alongside the main output, for mixing externally. Needs split "
             "stems (the default).")

    return ap


def apply_vamp(args, is_set) -> None:
    """Expand ``--vamp CHORDS`` in place: the literal "just hold this" call.

    Sets ``keys`` to CHORDS. Everything else a vamp wants (a static voicing,
    no drums, no interrupters) is the ground state already (musicgen.ground),
    so other flags apply as usual; what this adds is refusing flags that pick
    the chords some other way.

    ``is_set(dest) -> bool`` says whether the caller explicitly set a flag
    (CLI: it's in argv; API: it's in the spec).
    Raises :class:`SpecError` for flags that contradict a literal vamp.
    No-op when ``args.vamp`` is unset. Shared by the CLI and the web API.

    >>> import argparse
    >>> a = argparse.Namespace(vamp="C::maj7", song=None, keys=None,
    ...     random_roots=False, full_progression=False, keys_preset=None)
    >>> apply_vamp(a, lambda dest: False)
    >>> a.keys
    'C::maj7'
    """
    vamp = (getattr(args, "vamp", None) or "").strip()
    if not vamp:
        return
    conflicts = [flag for dest, flag in (
        ("song", "--song"), ("random_roots", "--random-roots"),
        ("full_progression", "--full-progression"),
        ("keys_preset", "--keys-preset"))
        if getattr(args, dest, None)]
    if is_set("keys") and args.keys and args.keys.strip() != vamp:
        conflicts.append("--keys")
    if conflicts:
        raise SpecError(
            f"--vamp holds one literal chord sequence; it can't be combined "
            f"with {', '.join(conflicts)}.")
    args.keys = vamp


def cli_set_predicate(ap, args, argv=None):
    """Return ``is_set(dest) -> bool`` for CLI-parsed ``args``: true when the
    value differs from the parser default or one of the flag's option strings
    appears in ``argv`` (so an explicit value equal to the default counts)."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    flags_by_dest: dict = {}
    for action in ap._actions:
        flags_by_dest.setdefault(action.dest, []).extend(action.option_strings)

    def is_set(dest: str) -> bool:
        if getattr(args, dest, None) != ap.get_default(dest):
            return True
        flags = flags_by_dest.get(dest, ())
        return any(tok == f or tok.startswith(f + "=")
                   for tok in tokens for f in flags)
    return is_set


def apply_arg_normalization(args) -> bool:
    """Clamp/normalize counterpoint + voicing-dependent args in place.

    Shared by the CLI and the web API so both honour the same guardrails
    (counterpoint forces split stems; dense voicing disables them). Returns
    whether split-stems was force-enabled by the counterpoint style.
    """
    counterpoint_forced_split = False
    if args.satb_style in ("counterpoint", "arpeggio"):
        if args.counterpoint_step <= 0.0:
            args.counterpoint_step = 0.5
        args.counterpoint_step = max(0.1, float(args.counterpoint_step))
        args.counterpoint_suspension_prob = max(
            0.0, min(1.0, float(args.counterpoint_suspension_prob)))
        args.counterpoint_anticipation_prob = max(
            0.0, min(1.0, float(args.counterpoint_anticipation_prob)))
        if not args.split_stems:
            args.split_stems = True
            counterpoint_forced_split = True
    else:
        args.counterpoint_step = max(0.1, float(args.counterpoint_step))
        args.counterpoint_suspension_prob = max(
            0.0, min(1.0, float(args.counterpoint_suspension_prob)))
        args.counterpoint_anticipation_prob = max(
            0.0, min(1.0, float(args.counterpoint_anticipation_prob)))

    # Dense voicing sounds every chord tone on one ensemble channel/timbre.
    if args.voicing == "dense":
        args.split_stems = False
    return counterpoint_forced_split


def song_overrides_from_args(args, include) -> dict:
    """Build the arrangement-override dict from parsed args, shared by the CLI
    and the web API.

    ``include(dest) -> bool`` decides whether a parameter contributes an
    override, so a song's authored defaults aren't clobbered by values nobody
    chose. The CLI passes :func:`cli_set_predicate` (true only for flags the
    user actually set); the web API, whose UI posts every control, passes true
    only for values that differ from the song's own
    (:func:`args_from_song_defaults`).
    """
    ov: dict = {}
    if include("bpm"):
        ov["tempo"] = args.bpm
    if include("instrument"):
        ov["instrument"] = args.instrument
    if include("chord_len"):
        ov["chord_length"] = args.chord_len
    if include("satb_style"):
        ov["satb"] = args.satb_style
    if include("swing"):
        ov["swing"] = float(args.swing)
    if include("pan_spread"):
        ov["pan_spread"] = float(args.pan_spread)
    bass: dict = {}
    if include("bass_style"):
        bass["style"] = args.bass_style
    if include("bass_step"):
        bass["step"] = float(args.bass_step)
    if include("bass_lock_kick"):
        bass["lock_kick"] = bool(args.bass_lock_kick)
    if bass:
        ov["bass"] = bass
    perc: dict = {}
    if include("perc_fill_rate"):
        perc["fill_rate"] = float(args.perc_fill_rate)
    if getattr(args, "no_perc", False):
        perc["main"] = ""  # explicit silence (gap-analysis I1)
    elif args.perc_main is not None and include("perc_main"):
        perc["main"] = args.perc_main
    if include("perc_ghost_rate"):
        perc["ghost_rate"] = float(args.perc_ghost_rate)
    if include("perc_ghost_note"):
        perc["ghost_note"] = args.perc_ghost_note
    if include("perc_pocket"):
        perc["pocket"] = args.perc_pocket or ""
    if perc:
        ov["perc"] = perc
    if include("voice_instrument"):
        voices: dict = {}
        for vi in args.voice_instrument:
            if "=" in str(vi):
                v, instr = str(vi).split("=", 1)
                voices[v.strip()] = instr.strip()
        if voices:
            ov["voices"] = voices
    return ov


def args_from_song_defaults(defaults: dict) -> dict:
    """The reverse of :func:`song_overrides_from_args`: a song's resolved
    defaults (:func:`musicgen.arrangement.resolve_defaults`) as parameter
    values, ``{dest: value}``.

    Every parameter that can override a song is stated, so comparing against
    these values tells which ones the user changed.
    """
    bass = defaults.get("bass") or {}
    perc = defaults.get("perc") or {}
    pocket = perc.get("pocket")
    if isinstance(pocket, dict):
        pocket = ",".join(f"{letter}:{beats}" for letter, beats in pocket.items())
    return {
        "bpm": int(defaults["tempo"]),
        "instrument": str(defaults["instrument"]),
        "voice_instrument": [f"{voice}={name}" for voice, name
                             in (defaults.get("voices") or {}).items()],
        "chord_len": defaults["chord_length"],
        "satb_style": defaults["satb"],
        "swing": float(defaults.get("swing") or 0.0),
        "pan_spread": float(defaults.get("pan_spread") or 0.0),
        "bass_style": bass.get("style", "follow"),
        "bass_step": float(bass.get("step", 0.5)),
        "bass_lock_kick": bool(bass.get("lock_kick")),
        "no_perc": False,
        "perc_main": perc.get("main") or "",
        "perc_interrupters": list(perc.get("interrupters") or []),
        "perc_fill_rate": float(perc.get("fill_rate", 0.0)),
        "perc_ghost_rate": float(perc.get("ghost_rate", 0.0)),
        "perc_ghost_note": str(perc.get("ghost_note", "c")),
        "perc_pocket": pocket or None,
    }
