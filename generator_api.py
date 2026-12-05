# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Programmatic API for the music generator — the seam the web UI builds on.

The CLI (`music_generator.main`) drives generation through ``sys.argv`` and writes
files to ``output/``. That's the wrong contract for an interactive app, which
wants to pass a structured spec and get a result *in memory* with metadata it can
render (stems, track info, warnings) — not scrape stdout or read a temp file.

This module is that contract:

    generate(spec)        -> GenerationResult   (midi bytes + tracks + warnings)
    validate(spec)        -> ValidationResult   (does this parse? where's the error?)
    parameter_schema()    -> list[ParamSpec]    (every flag, introspected from argparse)

It is a façade over the existing engine, reusing the shared, disk-free builders
extracted from ``main`` so the CLI and this seam drive one code path per mode:
``build_flat_midi`` (the ostinato loop) and ``song_overrides_from_args`` (the
arrangement override dict — the CLI and API pass different ``include``
predicates but share the builder). Invalid specs raise
``mg.SpecError`` rather than the CLI's ``SystemExit``. Generation is safe to run
concurrently without a lock: every request gets its own drum map and (when
seeded) its own ``random.Random``, and the engine's remaining process-global
caches are read-only and lock-protected. See tests/test_concurrency.py.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import logging
import random
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

import mido
import errors
import music_generator as mg
from progression_store import ProgressionStore



class GenerationError(RuntimeError):
    """A spec could not be turned into music (bad tokens, bad args, …).

    Carries optional structured fields so the web UI can show an *actionable*
    error — a machine-readable ``error_type``/``code`` and a human ``suggestion``
    ("Valid roots: C, Db, D, …") alongside the raw message. Plain
    ``GenerationError("msg")`` still works everywhere it did before: the fields
    fall back to a generic classification, so nothing that raises the bare form
    (songs, presets, the deep engine) has to change.
    """

    def __init__(self, message, *, error_type="generation_error",
                 suggestion="", code="ERR_GEN_000"):
        super().__init__(message)
        self.error_type = error_type
        self.suggestion = suggestion
        self.code = code

    def as_dict(self) -> dict:
        return {
            "error_type": self.error_type,
            "message": str(self),
            "suggestion": self.suggestion,
            "code": self.code,
        }


# Chord roots, in a friendly chromatic order (flats preferred), for
# "invalid chord" suggestions — the musically useful subset of NOTE_TO_PC,
# which also lists rarer spellings (B#, Fb, E#, Cb) we don't need to advertise.
_FRIENDLY_ROOTS = ["C", "Db", "D", "Eb", "E", "F",
                   "Gb", "G", "Ab", "A", "Bb", "B"]

# duration letter → what it means; the first letter of every rhythm token.
_DUR_CRIB = "w=whole, h=half, q=quarter, e=eighth, s=16th, t=32nd"


def _drum_letter_crib() -> str:
    """A short 'letter=name' crib drawn from the active drum map, for
    unknown-drum-letter suggestions. Falls back to the standard kit if the
    map can't be read."""
    common = [("b", "kick"), ("c", "snare"), ("g", "hi-hat"),
              ("i", "open-hat"), ("k", "ride"), ("j", "crash"),
              ("s", "tom"), ("f", "clap")]
    try:
        dm = mg.get_drum_map() or {}
    except (OSError, ValueError, KeyError):
        # get_drum_map may lazily load the percussion library from disk:
        # a missing/unreadable file (OSError), malformed JSON (ValueError),
        # or a map missing expected entries (KeyError) all just mean we
        # can't tailor the crib — fall back to the standard-kit letters.
        dm = {}
    have = [f"{ltr}={name}" for ltr, name in common if not dm or ltr in dm]
    return ", ".join(have) if have else "b=kick, c=snare, g=hi-hat, k=ride"


class ErrorClassifier:
    """Turns engine failures into actionable ``(error_type, suggestion, code)``.

    Two strategies, in order of preference:

    - **typed dispatch**: :class:`errors.TokenSyntaxError` subclasses carry
      ``error_type``/``code`` on the class; the suggestion registry here adds
      the human fix. Suggestions live in this layer (not on the exceptions)
      because they need runtime context — the active drum map, the friendly
      root list. Registry values are callables so the drum crib reflects the
      map active at classification time.
    - **message matching**: the fallback for errors that reach the boundary
      as bare strings (deep engine raises, ``SystemExit`` text). Pattern-
      matches the human strings the parsers historically raised. Unknown
      messages get a safe generic classification — never a crash.

    The error codes are documented in ``docs/reference/error-codes.md``.
    """

    def __init__(self) -> None:
        self._suggestions: dict[type, object] = {
            errors.InvalidKeyError: lambda: (
                "Chord roots are note names — try one of: "
                f"{', '.join(_FRIENDLY_ROOTS)} (optionally with a recipe, "
                "e.g. C::maj7)."),
            errors.InvalidRecipeError: lambda: (
                "That chord recipe isn't known. Browse Docs → Chord Recipes for "
                "valid names (e.g. maj7, min9, sus4, 13)."),
            errors.InvalidBassError: lambda: (
                "A slash chord needs a bass note after '/', e.g. C::maj7/G."),
            errors.InvalidDrumLetterError: lambda: (
                f"Valid drum letters: {_drum_letter_crib()} — see the drum "
                "legend under the pattern field for the full list."),
            errors.InvalidDurationError: lambda: (
                f"Each token starts with a duration letter ({_DUR_CRIB}), then "
                "the drum letters — e.g. qb = quarter kick, eg = eighth hi-hat."),
            errors.InvalidPresetError: lambda: (
                "That key preset name isn't known — check the spelling."),
            errors.InvalidRepetitionError: lambda: (
                "Repeats use *N — e.g. C*4, or [C, G]*2 for a group."),
            errors.EmptyTokenError: lambda: (
                "A token came out empty — check for a stray comma or a ':' with "
                "nothing after it."),
            errors.TokenSyntaxError: lambda: (
                "Check the chord and percussion tokens against Docs → Token grammar."),
        }

    def classify_exception(self, exc: BaseException) -> tuple[str, str, str]:
        """Typed dispatch when possible; message matching otherwise. A new
        exception subclass without its own registry entry inherits the
        nearest ancestor's suggestion via the MRO walk."""
        if isinstance(exc, errors.TokenSyntaxError):
            for klass in type(exc).__mro__:
                fn = self._suggestions.get(klass)
                if fn is not None:
                    return (exc.error_type, fn(), exc.code)
        return self.classify_message(str(exc))

    def classify_message(self, message: str) -> tuple[str, str, str]:
        """The string-matching fallback for bare error messages."""
        m = message or ""
        if re.search(r"[Bb]ad key '([^']*)'", m):
            return ("invalid_chord",
                    self._suggestions[errors.InvalidKeyError](),
                    "ERR_CHORD_001")
        if "has no tones" in m or "recipe" in m.lower():
            return ("invalid_recipe",
                    self._suggestions[errors.InvalidRecipeError](),
                    "ERR_CHORD_002")
        if re.search(r"[Mm]issing bass note", m):
            return ("invalid_chord",
                    self._suggestions[errors.InvalidBassError](),
                    "ERR_CHORD_003")
        if re.search(r"[Uu]nknown drum letter", m):
            return ("invalid_drum",
                    self._suggestions[errors.InvalidDrumLetterError](),
                    "ERR_PERC_001")
        if re.search(r"[Bb]ad duration|duration in token|[Ii]ncomplete token", m):
            return ("invalid_duration",
                    self._suggestions[errors.InvalidDurationError](),
                    "ERR_DUR_001")
        if "keys preset" in m.lower():
            return ("invalid_preset",
                    self._suggestions[errors.InvalidPresetError](),
                    "ERR_PRESET_001")
        if re.search(r"repetition|\*N", m):
            return ("invalid_syntax",
                    self._suggestions[errors.InvalidRepetitionError](),
                    "ERR_SYNTAX_001")
        if re.search(r"[Ee]mpty .*token|[Ee]mpty chain|[Ee]mpty base", m):
            return ("invalid_syntax",
                    self._suggestions[errors.EmptyTokenError](),
                    "ERR_SYNTAX_002")
        return ("generation_error",
                self._suggestions[errors.TokenSyntaxError](),
                "ERR_GEN_000")

    def classified(self, message: str) -> GenerationError:
        """Build a GenerationError with a suggestion inferred from its message."""
        error_type, suggestion, code = self.classify_message(message)
        return GenerationError(message, error_type=error_type,
                               suggestion=suggestion, code=code)

    def classified_exc(self, exc: BaseException) -> GenerationError:
        """Build a GenerationError classified from the exception itself."""
        error_type, suggestion, code = self.classify_exception(exc)
        return GenerationError(str(exc), error_type=error_type,
                               suggestion=suggestion, code=code)


_CLASSIFIER = ErrorClassifier()


# Module-level facades — the stable names callers and tests use.

def classify_exception(exc: BaseException) -> tuple[str, str, str]:
    """Map an exception to ``(error_type, suggestion, code)``. See
    :class:`ErrorClassifier`."""
    return _CLASSIFIER.classify_exception(exc)


def classify_error(message: str) -> tuple[str, str, str]:
    """Map a raw engine error message to ``(error_type, suggestion, code)``.
    The string-matching fallback behind :func:`classify_exception`."""
    return _CLASSIFIER.classify_message(message)


def _classified(message: str) -> GenerationError:
    return _CLASSIFIER.classified(message)


def _classified_exc(exc: BaseException) -> GenerationError:
    return _CLASSIFIER.classified_exc(exc)


@dataclass
class TrackInfo:
    index: int
    name: str | None
    program: int | None
    channel: int | None
    notes: int

    def as_dict(self) -> dict:
        return {
            "index": self.index, "name": self.name, "program": self.program,
            "channel": self.channel, "notes": self.notes,
        }


@dataclass
class GenerationResult:
    midi: bytes
    tracks: list[TrackInfo]
    duration_seconds: float
    mode: str
    warnings: list[str] = field(default_factory=list)
    envelope: list[float] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "tracks": [t.as_dict() for t in self.tracks],
            "duration_seconds": self.duration_seconds,
            "mode": self.mode,
            "warnings": self.warnings,
            "envelope": self.envelope,
        }


@dataclass
class ValidationResult:
    ok: bool
    error: str | None = None
    suggestion: str | None = None
    error_type: str | None = None

    def as_dict(self) -> dict:
        return {"ok": self.ok, "error": self.error,
                "suggestion": self.suggestion, "error_type": self.error_type}


# --- spec <-> CLI parser (introspection + coercion) -----------------------------

class ParameterSchema:
    """The bridge between JSON specs and the CLI parser, by introspection.

    Owns both directions of the seam: **inbound**, coercing a JSON-decoded
    spec dict into an ``argparse.Namespace`` the engine accepts
    (:meth:`namespace_from_spec`); **outbound**, describing every
    controllable flag as a UI-renderable spec (:meth:`specs`). Defaults and
    types always come from ``mg.build_parser()`` itself, so the API never
    hand-maintains a parallel list of flags.

    Presentation metadata (rack group, control kind, ranges) comes from the
    module-level PARAM_ANNOTATIONS, and HIDDEN_PARAMS hides CLI/render
    plumbing from :meth:`specs` — both looked up at call time so tests can
    patch them.
    """

    def actions_by_dest(self) -> dict[str, argparse.Action]:
        return {a.dest: a for a in mg.build_parser()._actions if a.dest != "help"}

    @staticmethod
    def coerce(action: argparse.Action | None, value):
        """Coerce a JSON-decoded value to what the engine expects for this flag."""
        if action is None or value is None:
            return value
        is_list = action.nargs in ("*", "+") or isinstance(action, argparse._AppendAction)
        if is_list:
            if isinstance(value, (list, tuple)):
                return [str(v) for v in value]
            if isinstance(value, str) and value.strip() == "":
                return []
            return [str(value)]
        if action.type is int:
            return int(value)
        if action.type is float:
            return float(value)
        if action.nargs == 0:  # store_true / store_false → boolean flag
            return bool(value)
        return value

    def namespace_from_spec(self, spec: dict) -> argparse.Namespace:
        """Start from the parser's full set of defaults, then apply spec
        overrides. Unknown keys are ignored rather than erroring (a 500)."""
        args = mg.build_parser().parse_args([])
        actions = self.actions_by_dest()
        for key, value in (spec or {}).items():
            if not hasattr(args, key):
                continue  # unknown key: ignore rather than 500
            setattr(args, key, self.coerce(actions.get(key), value))
        return args

    def specs(self) -> list[dict]:
        """Every controllable CLI parameter as a UI-renderable spec dict.

        Any flag not annotated in PARAM_ANNOTATIONS still appears (group
        'More', inferred control), so the UI can never silently omit a real
        instrument control; HIDDEN_PARAMS is the one deliberate exception.
        See docs/design-notes/controllability-audit.md.
        """
        defaults = vars(mg.build_parser().parse_args([]))
        out: list[dict] = []
        seen: set[str] = set()
        for action in mg.build_parser()._actions:
            dest = action.dest
            if dest in ("help",) or dest in seen or dest in HIDDEN_PARAMS:
                continue
            seen.add(dest)
            out.append(self._param_spec(action, defaults.get(dest)))
        return out

    def _param_spec(self, action: argparse.Action, default) -> dict:
        dest = action.dest
        ann = PARAM_ANNOTATIONS.get(dest, {})
        choices = list(action.choices) if action.choices else None
        is_list = action.nargs in ("*", "+") or isinstance(action, argparse._AppendAction)
        if action.nargs == 0:
            kind = "bool"
        elif choices and is_list:
            kind = "multichoice"
        elif choices:
            kind = "choice"
        elif action.type is int:
            kind = "int"
        elif action.type is float:
            kind = "float"
        elif is_list:
            kind = "list"
        else:
            kind = "str"
        spec = {
            "name": dest,
            "flag": (action.option_strings or [dest])[-1],
            "kind": kind,
            "choices": choices,
            "default": default,
            # A UI-facing "why you'd use it" tooltip can override the terser CLI
            # help via PARAM_ANNOTATIONS["…"]["help"]; otherwise fall back to the
            # argparse help so every control still gets *some* explanation.
            "help": (ann.get("help") or action.help or "").strip(),
            "group": ann.get("group", "More"),
            "control": ann.get("control", self._default_control(kind, choices)),
        }
        for opt in ("min", "max", "step", "multiline"):
            if opt in ann:
                spec[opt] = ann[opt]
        return spec

    @staticmethod
    def _default_control(kind: str, choices) -> str:
        if kind == "bool":
            return "toggle"
        if kind == "multichoice":
            return "chips"
        if kind == "choice":
            return "segmented" if choices and len(choices) <= 4 else "dropdown"
        if kind == "int":
            return "slider"
        if kind == "float":
            return "knob"
        if kind == "list":
            return "taglist"
        return "text"


_SCHEMA = ParameterSchema()


def _namespace_from_spec(spec: dict) -> argparse.Namespace:
    return _SCHEMA.namespace_from_spec(spec)


# --- result extraction ---------------------------------------------------------

class ResultSerializer:
    """Converts the engine's internal structures into the API's DTOs.

    Everything the web layer renders about a take comes through here: the
    per-track summaries (:meth:`track_infos`), the note-density envelope
    (:meth:`envelope_from_bytes`), and the assembled
    :class:`GenerationResult` (:meth:`result` from a live ``MidiOut``,
    :meth:`result_from_bytes` from rendered bytes, e.g. the song path).
    """

    @staticmethod
    def channel_name(channel: int | None) -> str | None:
        if channel is None:
            return None
        if channel == getattr(mg, "DRUM_CH", 9):
            return "drums"
        order = getattr(mg, "VOICE_ORDER", [])
        if 0 <= channel < len(order):
            return order[channel]
        return f"ch{channel}"

    def track_infos(self, midifile) -> list[TrackInfo]:
        infos: list[TrackInfo] = []
        for i, track in enumerate(midifile.tracks):
            name = program = channel = None
            notes = 0
            for msg in track:
                if msg.type == "track_name":
                    name = msg.name
                elif msg.type == "program_change":
                    program = msg.program
                    if channel is None:
                        channel = msg.channel
                elif msg.type == "note_on" and msg.velocity > 0:
                    notes += 1
                    if channel is None:
                        channel = msg.channel
            if notes == 0 and program is None and name is None:
                continue  # skip the tempo/meta-only track
            infos.append(TrackInfo(i, name or self.channel_name(channel),
                                   program, channel, notes))
        # In merged/dense mode the single melodic track sits on channel 0 and
        # would be mislabeled "soprano" — call the lone harmony track
        # "ensemble" instead.
        melodic = [t for t in infos if t.name != "drums"]
        if len(melodic) == 1 and melodic[0].name in getattr(mg, "VOICE_ORDER", []):
            melodic[0].name = "ensemble"
        return infos

    @staticmethod
    def envelope_from_bytes(data: bytes, duration: float,
                            buckets: int = 60) -> list[float]:
        """A coarse, time-bucketed note-density envelope (0..1 per bucket) for
        a lightweight "waveform" visual in the webapp (webapp-ui-design.md's
        waveform display, still missing as of ui-ux-roadmap.md Thread C).

        Computed here via ``mido``'s tempo-aware absolute timing (iterating a
        ``MidiFile`` merges tracks and converts tick deltas to seconds using
        the tempo map) rather than re-parsed client-side — MIDI tick/tempo
        math is easy to get subtly wrong in a hand-rolled parser, and this
        project already trusts mido elsewhere (tests, MidiOut).
        """
        if duration <= 0 or buckets <= 0:
            return [0.0] * max(buckets, 0)
        mid = mido.MidiFile(file=io.BytesIO(data))
        counts = [0.0] * buckets
        t = 0.0
        for msg in mid:
            t += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                idx = min(buckets - 1, max(0, int((t / duration) * buckets)))
                counts[idx] += msg.velocity
        peak = max(counts) or 1.0
        return [round(c / peak, 3) for c in counts]

    def result(self, midi, duration: float, mode: str) -> GenerationResult:
        """Assemble a GenerationResult from a live ``MidiOut``."""
        data = midi.to_bytes()
        return GenerationResult(
            midi=data,
            tracks=self.track_infos(midi.mid),
            duration_seconds=duration,
            mode=mode,
            envelope=self.envelope_from_bytes(data, duration),
        )

    def result_from_bytes(self, data: bytes, mode: str) -> GenerationResult:
        """Assemble a GenerationResult from already-rendered MIDI bytes
        (duration read from the file's own tempo map)."""
        mid = mido.MidiFile(file=io.BytesIO(data))
        duration = float(mid.length)
        return GenerationResult(
            data, self.track_infos(mid), duration, mode,
            envelope=self.envelope_from_bytes(data, duration))


_SERIALIZER = ResultSerializer()


def _track_infos(midifile) -> list[TrackInfo]:
    return _SERIALIZER.track_infos(midifile)


def envelope_from_bytes(data: bytes, duration: float, buckets: int = 60) -> list[float]:
    """Note-density envelope for the webapp's waveform visual. See
    :meth:`ResultSerializer.envelope_from_bytes`."""
    return _SERIALIZER.envelope_from_bytes(data, duration, buckets)


# --- the seam ------------------------------------------------------------------

_LOG = logging.getLogger("generator_api")


def _spec_hash(spec: dict) -> str:
    """A short stable fingerprint of a spec, for correlating log lines with
    a reproducible input without dumping the whole spec at every boundary."""
    payload = json.dumps(spec or {}, sort_keys=True, default=str)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]


def _log_failure(spec: dict, err: GenerationError, cause: BaseException) -> None:
    """Structured error-boundary log: spec hash + error code/type + stack.

    One line per failed generation, with enough to debug production issues
    without verbose mode: grep the code, replay the spec by its hash.
    """
    _LOG.error(
        "generation failed spec=%s code=%s type=%s: %s",
        _spec_hash(spec), err.code, err.error_type, err,
        exc_info=cause,
    )


def generate(spec: dict) -> GenerationResult:
    """Turn a spec into music, in memory. Never writes to ``output/``.

    Safe to call concurrently: every render path is hermetic (per-request
    drum map + RNG, per-request temp files), so requests run in parallel
    without a lock — see tests/test_concurrency.py.
    """
    try:
        result = _generate_impl(spec)
    except GenerationError as exc:
        # Already-structured errors pass through; bare ones (raised deep in
        # the engine / here) get classified so they gain a suggestion too.
        err = exc
        if not (exc.suggestion or exc.error_type != "generation_error"):
            err = _classified(str(exc))
        _log_failure(spec, err, exc)
        if err is exc:
            raise
        raise err from exc
    except errors.TokenSyntaxError as exc:  # typed DSL errors: exact classification
        err = _classified_exc(exc)
        _log_failure(spec, err, exc)
        raise err from exc
    except mg.SpecError as exc:  # invalid spec (bad voice-instrument, …)
        err = _classified_exc(exc)
        _log_failure(spec, err, exc)
        raise err from exc
    except SystemExit as exc:  # argparse guard rails
        err = _classified(str(exc) or "invalid arguments")
        _log_failure(spec, err, exc)
        raise err from exc
    except Exception as exc:  # surface a readable message to the UI
        err = _classified(f"{type(exc).__name__}: {exc}")
        _log_failure(spec, err, exc)
        raise err from exc
    _LOG.info("generation ok spec=%s mode=%s duration=%.2fs",
              _spec_hash(spec), result.mode, result.duration_seconds)
    return result


# Resource bounds for the web boundary (the UI advertises 4–600s and
# 40–300bpm via PARAM_ANNOTATIONS; these are the hard caps behind them).
# The CLI is not bound by these — it drives the engine directly.
_MAX_SECONDS = 600.0
_MAX_BPM = 960


def _check_bounds(args) -> None:
    """Reject non-positive or resource-abusive duration/tempo up front,
    as a structured error — a fuzzed spec like ``seconds=-1.5`` used to
    'succeed' with a nonsense negative-duration result, and ``seconds=1e6``
    would happily try to render a twelve-day piece."""
    seconds = float(args.seconds)
    if not (0.0 < seconds <= _MAX_SECONDS):
        raise GenerationError(
            f"seconds must be between 0 and {_MAX_SECONDS:.0f}, got {seconds}",
            error_type="invalid_argument",
            suggestion=f"Pick a length from 1 to {_MAX_SECONDS:.0f} seconds.",
            code="ERR_ARG_001")
    bpm = float(args.bpm)
    if not (0.0 < bpm <= _MAX_BPM):
        raise GenerationError(
            f"bpm must be between 1 and {_MAX_BPM}, got {bpm}",
            error_type="invalid_argument",
            suggestion="Pick a tempo between 40 and 300 BPM.",
            code="ERR_ARG_002")


def _generate_impl(spec: dict) -> GenerationResult:
    """The generation pipeline behind :func:`generate` (which owns error
    classification and boundary logging): spec → argparse namespace →
    per-request context (drum map, RNG) → one of the render paths
    (arrangement song via a temp file, or in-memory flat build) →
    GenerationResult.

    Both paths are hermetic: the drum map is loaded per request and the RNG
    is a private ``random.Random`` when a seed is given, so a request
    neither reads nor mutates process-global engine state — which is what
    makes lock-free concurrent generation safe.
    """
    # Raw song YAML text (e.g. from the lead-sheet importer) — an alternative
    # to args.song's file path so the webapp never has to write the imported
    # song anywhere durable. Not an argparse flag, so pulled from the raw
    # spec dict directly rather than through _namespace_from_spec.
    song_yaml_text = spec.get("song_yaml")
    args = _namespace_from_spec(spec)
    # --vamp: the literal "hold this chord" shorthand. A flag counts as set
    # when the caller put it in the spec (the webapp hides vamp, so this is
    # for API callers sending e.g. {"vamp": "C::maj7"}).
    mg.apply_vamp(args, lambda dest: dest in spec)

    if getattr(args, "keys_preset", None):
        presets = mg.load_key_presets()
        preset = presets.get(args.keys_preset)
        if not preset:
            raise errors.InvalidPresetError(
                f"Unknown keys preset '{args.keys_preset}'")
        args.keys = ",".join(preset)

    mg.apply_arg_normalization(args)
    # Per-request context: a private drum map and (when seeded) a private
    # Random. random.Random(seed) yields the same stream random.seed(seed)
    # did, so seeded output is byte-identical to the old global-seeding path.
    drum_map = mg.load_drum_map_from(
        Path(args.perc_lib) if args.perc_lib else mg.DEFAULT_PERC_LIB)
    rng = random.Random(args.seed) if args.seed is not None else None

    # ----- arrangement (YAML song): renders to disk; round-trip a temp file -----
    if args.song or song_yaml_text:
        import tempfile
        import arrangement

        # Forward every UI param as an override so changes (bpm, instrument, …)
        # take effect. Unlike the CLI — which forwards only flags the user set,
        # to preserve a song's authored defaults — every web control carries an
        # explicit value, so the include predicate is always true. Params
        # load_song() doesn't extract (chords, chords_order) keep the YAML's own
        # defaults.
        arr_overrides = mg.song_overrides_from_args(args, lambda *a: True)

        with tempfile.TemporaryDirectory(prefix="mg_song_") as tmp:
            song_path = args.song
            if song_yaml_text:
                song_path = str(Path(tmp) / "uploaded_song.yml")
                Path(song_path).write_text(song_yaml_text, encoding="utf-8")
            song_spec = arrangement.load_spec(
                song_path, vel_mode_chords=args.velocity_mode_chords,
                vel_mode_drums=args.velocity_mode_drums,
                overrides=arr_overrides)
            out = str(Path(tmp) / "song.mid")
            arrangement.render(song_spec, out, rng=rng, drum_map=drum_map)
            data = Path(out).read_bytes()
        return _SERIALIZER.result_from_bytes(data, "song")

    # ----- flat (chord progression) -----
    _check_bounds(args)  # songs use their own section lengths; flat only
    midi, _meta = mg.build_flat_midi(args, rng=rng, drum_map=drum_map)
    if args.full_progression:
        result_mode = "full-progression"
    elif args.random_roots or not args.keys:
        result_mode = "random-roots"
    else:
        result_mode = "progression"
    return _SERIALIZER.result(midi, float(args.seconds), result_mode)


# --- chord-token parsing (powers the harmony editor's chip strip + errors) -----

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
        pc, is_minor = mg.parse_key_name(t)
        return {
            "token": t, "label": _PCN[pc] + ("m" if is_minor else ""),
            "root": _PCN[pc], "recipe": "min" if is_minor else None,
            "inversion": None, "bass": None, "notes": [], "bare": True,
            "root_pc": pc, "pcs": [], "bass_pc": None,
        }
    cd = mg.parse_colon_key_token(t)
    base, slash = (t.rsplit("/", 1) + [None])[:2] if "/" in t else (t, None)
    seg = [p.strip() for p in base.split(":")]
    root_part = seg[0]
    inv = seg[1] if len(seg) > 1 and seg[1] else None
    rec = seg[2] if len(seg) > 2 and seg[2] else None
    root_pc, is_minor = mg.parse_key_name(root_part)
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
            inner = [x.strip() for x in body[1:-1].split(",") if x.strip()]
            segs.append({
                "type": "group", "reps": reps,
                "chords": [_describe_token(x) for x in inner],
            })
        else:
            d = _describe_token(body)
            d.update({"type": "chord", "reps": reps})
            segs.append(d)
    return segs


def parse_keys(keys: str, mode: str = "ostinato") -> dict:
    """Parse a --keys chart into structured chords for the editor.

    Returns ``{ok, chords, segments, total, error, error_index, error_span}``.
    ``chords`` is the fully expanded progression (after ``*N`` / ``[...]``);
    ``segments`` is the top-level structure (chords + groups with repeat counts)
    so the UI can render long, repetitive charts compactly. ``total`` is the
    expanded chord count. On error, ``error_index``/``error_span`` point at the
    offending top-level token.
    """
    keys = keys or ""
    try:
        expanded = mg.key_roots(mode, keys)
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
                mg.key_roots(mode, tok)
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
    import json
    try:
        lib = json.loads(
            (REPO_ROOT / "library" / "percussion_library.json").read_text())
        out = {}
        for info in (lib.get("drum_map") or {}).values():
            if isinstance(info, dict) and "note" in info:
                out[info["note"]] = info.get("label", str(info["note"]))
        return out
    except Exception:
        return {}


# REPO_ROOT for the library path (generator_api lives at the repo root).
REPO_ROOT = Path(__file__).resolve().parent


def _describe_drum_token(tok: str, drum_map, note_labels: dict) -> dict:
    try:
        beats, hits = mg.parse_single_token(tok, drum_map)
        return {
            "token": tok, "ok": True, "dur": tok.strip()[0].lower(),
            "beats": beats, "rest": len(hits) == 0,
            "hits": [note_labels.get(h.note, f"n{h.note}") for h in hits],
        }
    except Exception as exc:
        return {"token": tok, "ok": False, "error": str(exc),
                "suggestion": classify_exception(exc)[1]}


def _describe_chord_interrupt_token(tok: str) -> dict:
    t = tok.strip()
    ln = t[:1].lower()
    if ln not in mg.DUR_MAP:
        return {"token": tok, "ok": False, "error": f"Bad duration in '{tok}'"}
    flag = t[1:].strip().lower()
    if flag not in ("c", "r"):
        return {"token": tok, "ok": False,
                "error": f"Must end with c (chord) or r (rest): '{tok}'"}
    return {"token": tok, "ok": True, "dur": ln, "beats": mg.DUR_MAP[ln],
            "rest": flag == "r", "hits": [] if flag == "r" else ["chord"]}


def parse_perc(pattern: str, kind: str = "drums") -> dict:
    """Parse a percussion / interrupter motif into per-token structured info.

    ``kind='drums'`` uses the active drum map (perc_main / perc_interrupters);
    ``kind='chord'`` is the chord-interrupter grammar (``c``=play chord, ``r``=rest).
    Returns ``{ok, tokens:[{token, dur, beats, rest, hits, ok, error?}], error}``.
    """
    pattern = pattern or ""
    note_labels = _drum_note_labels() if kind == "drums" else {}
    drum_map = mg.get_drum_map() if kind == "drums" else None
    tokens, first_err, suggestion = [], None, None
    # Split on commas but not inside [...] modifier blocks (e.g. qk[vel+10,prob0.5]).
    for raw, _off in _split_top_level(pattern):
        tok = raw.strip()
        if not tok:
            continue
        d = (_describe_chord_interrupt_token(tok) if kind == "chord"
             else _describe_drum_token(tok, drum_map, note_labels))
        tokens.append(d)
        if not d["ok"] and first_err is None:
            first_err = d["error"]
            # Typed classification stashed by _describe_drum_token; the
            # chord-interrupter grammar only has message-based fallback.
            suggestion = d.get("suggestion") or classify_error(first_err)[1]
    return {"ok": first_err is None, "tokens": tokens, "error": first_err,
            "suggestion": suggestion}


def validate(spec: dict) -> ValidationResult:
    """Cheap check: can this spec be generated? Returns the failure message if
    not, so the editor can show inline feedback instead of a dead player."""
    try:
        generate(spec)
        return ValidationResult(ok=True)
    except GenerationError as exc:
        return ValidationResult(ok=False, error=str(exc),
                                suggestion=exc.suggestion or None,
                                error_type=exc.error_type)


# --- schema (introspected, never hand-mirrored) --------------------------------

def parameter_schema() -> list[dict]:
    """Every controllable CLI parameter as a UI-renderable spec, derived from
    build_parser. See :class:`ParameterSchema`."""
    return _SCHEMA.specs()


# Baggage cut from the webapp control surface (controllability-audit.md):
# CLI/render plumbing that isn't an instrument control. The underlying flags
# still work on the CLI and in song YAML — see parameter_schema()'s docstring.
HIDDEN_PARAMS: set[str] = {
    "out", "no_play", "song", "sf2", "perc_lib", "overwrite",
    # --vamp is a shorthand over controls the rack already shows (keys,
    # SATB style, percussion); the UI sets those directly.
    "vamp",
}

# Presentation metadata: which rack panel a flag lives in, its control, ranges.
# Completeness is guaranteed by parameter_schema's catch-all, so this only needs
# to grow when we want nicer placement — never to keep the UI in sync.
PARAM_ANNOTATIONS: dict[str, dict] = {
    # Engine
    "seconds": {"group": "Engine", "control": "slider", "min": 4, "max": 600, "step": 2,
                "help": "How long the piece runs, in seconds. (Songs use their "
                        "own per-section lengths, so this is ignored for them.)"},
    "bpm": {"group": "Engine", "control": "slider", "min": 40, "max": 300, "step": 1,
            "help": "Tempo, in beats per minute — higher is faster."},
    "seed": {"group": "Engine", "control": "int", "min": 0, "max": 999999,
             "help": "The random seed. Same seed + same settings replays the "
                     "exact same music; change it (or hit ⚄ new take) for a "
                     "fresh variation."},
    "chord_len": {"group": "Engine", "control": "segmented",
                  "help": "How long each chord rings before the next: q=quarter, "
                          "e=eighth, s=sixteenth, h=half. Shorter = busier."},
    # Harmony
    "keys": {"group": "Harmony", "control": "text", "multiline": True,
             "help": "The chord progression, in the token grammar (e.g. "
                     "'C::maj7, A::min9, D::min7, G::13'). The heart of the patch. "
                     "Cycled to fill the piece; ignored if Random Roots is on."},
    "keys_preset": {"group": "Harmony", "control": "text"},
    "random_roots": {"group": "Harmony", "control": "bool",
                     "help": "Ignore Keys and shuffle a circle-of-fifths for the "
                             "chord roots instead — a new take every run."},
    "full_progression": {"group": "Harmony", "control": "bool",
                         "help": "Play the roots through once with no looping — "
                                 "your Keys chart, or the full circle-of-fifths "
                                 "if Keys is empty — instead of cycling."},
    "chords": {"group": "Harmony", "control": "chips",
               "help": "When no explicit keys are given, the chord families the "
                       "generator draws from (triads, sevenths, quartal, …)."},
    "chords_order": {"group": "Harmony", "control": "segmented",
                     "help": "With several chord families on, how the next chord "
                             "is chosen: random, or round-robin (cycles through "
                             "them in turn)."},
    "chord_interrupters": {"group": "Harmony", "control": "taglist"},
    "chord_fill_rate": {"group": "Harmony", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                        "help": "0 = every chord plays straight; higher = chord "
                                "'interrupter' motifs break up the changes more often."},
    # Voicing
    "voicing": {"group": "Voicing", "control": "segmented",
                "help": "SATB = clean 4-voice harmony. Dense = sounds every chord "
                        "tone across the register (lush 11ths/13ths, clusters) on "
                        "one timbre — richer and more complex."},
    "satb_style": {"group": "Voicing", "control": "segmented",
                   "help": "Block = re-voice a fresh chord each hit. Static = "
                           "hold one voicing (no wobble). Counterpoint / arpeggio "
                           "= flowing, independent melodic lines."},
    "instrument": {"group": "Voicing", "control": "text",
                   "help": "The sound for the harmony — a name alias like 'epiano' "
                           "or 'strings', or a raw GM program number 0–127."},
    "voice_instrument": {"group": "Voicing", "control": "taglist"},
    "counterpoint_step": {"group": "Voicing", "control": "knob", "min": 0.1, "max": 2, "step": 0.05,
                          "help": "How fast counterpoint lines move, in beats per "
                                  "note — lower is faster and busier. "
                                  "(Counterpoint style only.)"},
    "counterpoint_suspension_prob": {"group": "Voicing", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                                     "help": "Chance a voice holds its note through "
                                             "a chord change (a suspension) for "
                                             "tension. 0 = never, 1 = always."},
    "counterpoint_anticipation_prob": {"group": "Voicing", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                                       "help": "Chance a voice moves early into the "
                                               "next chord (an anticipation). "
                                               "0 = never, 1 = always."},
    # Bass
    "bass_style": {"group": "Bass", "control": "dropdown",
                   "help": "How the bass line is built: 'follow' tracks the "
                           "harmony, or pick an independent line (root, octaves, "
                           "fifths, walking, arp). 'none' drops the bass entirely."},
    "bass_step": {"group": "Bass", "control": "knob", "min": 0.125, "max": 2, "step": 0.125,
                  "help": "Bass note speed, in beats: 0.5 = eighths, 1 = quarters. "
                          "(Ignored when bass style is 'follow'.)"},
    # Melody
    "melody": {"group": "Melody", "control": "text", "multiline": True,
               "help": "A hand-written top line in scale degrees (e.g. "
                       "'q1 q3 q5 h1'); loops to fill the piece, key inferred "
                       "from the chords. Leave empty for no lead."},
    "melody_relative": {"group": "Melody", "control": "segmented",
                        "help": "Degrees resolve against the section key, or "
                                "anchor to each chord's root so the motif refits "
                                "every chord."},
    "melody_octave": {"group": "Melody", "control": "slider", "min": 2, "max": 8, "step": 1,
                      "help": "Which octave the melody sits in — higher is brighter."},
    "melody_transform": {"group": "Melody", "control": "segmented",
                         "help": "Apply a classic transform to the line: invert "
                                 "(flip up/down), retrograde (reverse), or augment "
                                 "(stretch)."},
    "melody_key": {"group": "Melody", "control": "text"},
    "melody_mode": {"group": "Melody", "control": "text"},
    # Percussion
    "perc_main": {"group": "Percussion", "control": "text", "multiline": True,
                  "help": "The main drum loop, as tokens (e.g. 'qk, eh, qc, eh'). "
                          "Leave empty for no drums."},
    "perc_interrupters": {"group": "Percussion", "control": "taglist",
                          "help": "Fill motifs that occasionally break up the main "
                                  "loop; how often is set by perc fill rate."},
    "perc_stages": {"group": "Percussion", "control": "taglist"},
    "perc_fill_rate": {"group": "Percussion", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                       "help": "0 = a locked, repeating groove; higher = drums swap "
                               "in fill motifs more often. 1 = constantly changing."},
    "perc_fill_curve": {"group": "Percussion", "control": "text"},
    "perc_main_key": {"group": "Percussion", "control": "text",
                      "help": "Pick a named groove from the percussion library "
                              "instead of typing a pattern."},
    "perc_intr_keys": {"group": "Percussion", "control": "taglist"},
    # Dynamics
    "velocity_mode_chords": {"group": "Dynamics", "control": "segmented",
                             "help": "How hard chords are struck: uniform (even), "
                                     "random, or human (subtle natural variation). "
                                     "Reach for human on organic jazz or classical."},
    "velocity_mode_drums": {"group": "Dynamics", "control": "segmented",
                            "help": "How hard drums are struck: uniform (even), "
                                    "random, or human (subtle natural variation). "
                                    "human keeps a live-drummer feel; uniform suits "
                                    "electronic grooves."},
    "swing": {"group": "Dynamics", "control": "knob", "min": 0, "max": 0.75, "step": 0.01,
              "help": "Delays each off-beat for a swung feel. 0 = straight "
                      "eighths, 0.5 = triplet swing."},
    "pan_spread": {"group": "Dynamics", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                   "help": "Spreads the voices across the stereo field. "
                           "0 = centered, 1 = wide."},
    # Render
    "split_stems": {"group": "Render", "control": "toggle",
                    "help": "On = each voice on its own MIDI track/channel (needed "
                            "for per-voice instruments & independent bass). "
                            "Off = merge into one track."},
}


# --- songs and presets -------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent
SONGS_DIR = REPO_ROOT / "songs"
USER_SONGS_DIR = SONGS_DIR / "user"          # songs saved from the web Song editor
PRESETS_DIR = REPO_ROOT / "presets" / "user"

_SLUG_UNSAFE_RE = re.compile(r"[^a-z0-9_-]+")
_SLUG_DASH_RUN_RE = re.compile(r"-{2,}")


def slugify(name: str) -> str:
    """Turn arbitrary text into a filesystem-safe identifier: lowercase,
    ``[a-z0-9_-]+``, no leading/trailing hyphens or repeated hyphens.

    Every preset/song name that reaches the filesystem goes through this —
    it's the only thing standing between a name coming from an HTTP path
    parameter and a path-traversal write (``../../etc/passwd``), since a raw
    ``PRESETS_DIR / f"{name}.json"`` does not resolve or reject ``..``
    segments. Underscores are kept literal (not folded to ``-``) so this is
    idempotent for existing ``songs/*.yml`` filenames like
    ``four_organs`` / ``girl_from_ipanema`` — a raw name already in that form
    round-trips unchanged, so it's safe to apply on every read as well as
    every write.
    """
    slug = _SLUG_UNSAFE_RE.sub("-", name.strip().lower())
    slug = _SLUG_DASH_RUN_RE.sub("-", slug).strip("-")
    return slug or "untitled"


def _safe_path_for(directory: Path, name: str, suffix: str) -> Path:
    """Slugify ``name`` and join it to ``directory``, then verify the result
    can't have escaped (defense in depth on top of slugify's character
    restriction)."""
    path = directory / f"{slugify(name)}{suffix}"
    if path.resolve().parent != directory.resolve():
        raise GenerationError(f"Invalid name '{name}'")
    return path


def _song_path(name: str) -> Path | None:
    """Resolve a song name to its .yml, user songs shadowing built-ins.
    Goes through :func:`_safe_path_for`, so a name from an HTTP path can't
    escape the songs directories."""
    for base in (USER_SONGS_DIR, SONGS_DIR):
        p = _safe_path_for(base, name, ".yml")
        if p.exists():
            return p
    return None


def list_songs() -> list[dict]:
    """List all available songs — built-ins plus user songs (which shadow a
    built-in of the same name and are flagged ``user: True``).

    Title/description come from a real YAML parse, so block scalars
    (``description: >`` spanning several lines) and quoted values read
    correctly. An unparseable file still lists, under its filename."""
    import yaml

    by_name: dict[str, dict] = {}
    for base, is_user in ((SONGS_DIR, False), (USER_SONGS_DIR, True)):
        if not base.exists():
            continue
        for yml in sorted(base.glob("*.yml")):
            title, description = yml.stem, ""
            try:
                data = yaml.safe_load(yml.read_text(encoding="utf-8"))
            except (OSError, yaml.YAMLError):
                data = None
            if isinstance(data, dict):
                title = str(data.get("title") or title).strip()
                description = " ".join(str(data.get("description") or "").split())
            by_name[yml.stem] = {
                "name": yml.stem, "title": title,
                "description": description, "user": is_user,
            }
    return sorted(by_name.values(), key=lambda s: (not s["user"], s["title"].lower()))


def load_song(name: str) -> dict:
    """Load a song YAML and return all params (defaults + derived)."""
    import yaml

    song_path = _song_path(name)
    if song_path is None:
        raise GenerationError(f"Song '{name}' not found")

    try:
        song_data = yaml.safe_load(song_path.read_text())
    except Exception as e:
        raise GenerationError(f"Failed to parse song '{name}': {e}")

    spec = {"song": str(song_path)}

    # Extract top-level song properties
    if "tempo" in song_data:
        spec["bpm"] = song_data["tempo"]
    if "soundfont" in song_data:
        spec["sf2"] = song_data["soundfont"]

    # Extract defaults section
    defaults = song_data.get("defaults", {})
    if "instrument" in defaults:
        spec["instrument"] = defaults["instrument"]
    if "voices" in defaults:
        voices = defaults["voices"]
        if voices:
            voice_instrument = []
            for voice, instr in voices.items():
                voice_instrument.append(f"{voice}={instr}")
            spec["voice_instrument"] = voice_instrument

    bass_cfg = defaults.get("bass", {})
    if isinstance(bass_cfg, dict):
        if "style" in bass_cfg:
            spec["bass_style"] = bass_cfg["style"]
        if "step" in bass_cfg:
            spec["bass_step"] = bass_cfg["step"]

    if "satb" in defaults:
        spec["satb_style"] = defaults["satb"]
    if "chord_length" in defaults:
        spec["chord_len"] = defaults["chord_length"]

    perc_cfg = defaults.get("perc", {})
    if isinstance(perc_cfg, dict):
        if "main" in perc_cfg:
            spec["perc_main"] = perc_cfg["main"]
        if "interrupters" in perc_cfg:
            spec["perc_interrupters"] = perc_cfg["interrupters"]
        if "fill_rate" in perc_cfg:
            spec["perc_fill_rate"] = perc_cfg["fill_rate"]

    # Extract chord progression from sections
    sections = song_data.get("sections", [])
    if sections:
        keys_list = []
        for section in sections:
            section_keys = section.get("keys", "")
            if section_keys:
                reps = section.get("repeat", 1)
                for _ in range(reps):
                    keys_list.append(section_keys)
        if keys_list:
            spec["keys"] = ", ".join(keys_list)

    return spec


def load_song_raw(name: str) -> dict:
    """Return the raw song document (title, tempo, defaults, sections) for the
    Song editor — the full arrangement, not the flattened play spec."""
    import yaml

    path = _song_path(name)
    if path is None:
        raise GenerationError(f"Song '{name}' not found")
    try:
        data = yaml.safe_load(path.read_text())
    except Exception as e:
        raise GenerationError(f"Failed to parse song '{name}': {e}")
    return data if isinstance(data, dict) else {}


def generate_song(raw: dict) -> GenerationResult:
    """Render an in-memory song document (defaults + sections) straight to MIDI,
    without a durable file. Powers the Song editor's Generate & Play.

    Unlike ``generate({"song_yaml": ...})`` this applies no UI overrides — the
    document's own defaults are the whole story. Hermetic like ``generate``:
    a per-request drum map, and errors come back classified/structured.
    """
    if not isinstance(raw, dict) or not raw.get("sections"):
        raise GenerationError("A song needs at least one section.",
                              error_type="invalid_song",
                              suggestion="Add a section with some chords.",
                              code="ERR_SONG_001")
    try:
        import tempfile

        import arrangement

        song_spec = arrangement.build_spec(
            raw, vel_mode_chords="human", vel_mode_drums="human")
        drum_map = mg.load_drum_map_from(mg.DEFAULT_PERC_LIB)
        with tempfile.TemporaryDirectory(prefix="mg_song_") as tmp:
            out = str(Path(tmp) / "song.mid")
            arrangement.render(song_spec, out, drum_map=drum_map)
            data = Path(out).read_bytes()
        return _SERIALIZER.result_from_bytes(data, "song")
    except GenerationError:
        raise
    except errors.TokenSyntaxError as exc:
        raise _classified_exc(exc) from exc
    except Exception as exc:
        raise _classified(f"{type(exc).__name__}: {exc}") from exc


def save_user_song(name: str, data: dict) -> dict:
    """Write a song document to songs/user/<slug>.yml. User songs shadow a
    built-in of the same name; built-ins are never overwritten."""
    import yaml

    if not isinstance(data, dict) or not data.get("sections"):
        raise GenerationError("A song needs at least one section.",
                              error_type="invalid_song",
                              suggestion="Add a section with some chords.",
                              code="ERR_SONG_001")
    USER_SONGS_DIR.mkdir(parents=True, exist_ok=True)
    path = _safe_path_for(USER_SONGS_DIR, str(name), ".yml")
    slug = path.stem
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    return {"name": slug, "path": str(path), "user": True}


THEORY_DEMOS_PATH = REPO_ROOT / "library" / "theory_demos.json"
_DEMOS_LOCK = threading.Lock()
_DEMOS_CACHE: list[dict] | None = None


def _spec_from_cli_args(argv: list[str]) -> dict:
    """Parse CLI flags into a web spec holding only the non-default values,
    so the UI can lay it over the engine's defaults. Raises GenerationError
    on flags the parser rejects."""
    ap = mg.build_parser()
    try:
        ns = ap.parse_args([str(a) for a in argv])
    except SystemExit as exc:
        raise GenerationError(f"Invalid demo arguments: {argv}") from exc
    return {dest: value for dest, value in vars(ns).items()
            if value != ap.get_default(dest)}


def list_demos() -> list[dict]:
    """The bundled theory demos (library/theory_demos.json): one short render
    per harmonic idea. Each entry carries its CLI ``args`` and the equivalent
    ``spec`` (non-default values only) for the webapp. Read once, cached."""
    global _DEMOS_CACHE
    with _DEMOS_LOCK:
        if _DEMOS_CACHE is None:
            raw = json.loads(THEORY_DEMOS_PATH.read_text(encoding="utf-8"))
            _DEMOS_CACHE = [
                {"name": d["slug"], "title": d["title"],
                 "category": d["category"], "description": d["description"],
                 "args": list(d["args"]), "spec": _spec_from_cli_args(d["args"])}
                for d in raw["demos"]
            ]
        return [dict(d, spec=dict(d["spec"])) for d in _DEMOS_CACHE]


def list_presets() -> list[dict]:
    """List user presets with metadata."""
    presets = []
    PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    for preset_file in sorted(PRESETS_DIR.glob("*.json")):
        try:
            import json
            data = json.loads(preset_file.read_text())
            presets.append({
                "name": preset_file.stem,
                "title": data.get("title", preset_file.stem),
                "description": data.get("description", ""),
                "saved": data.get("saved", ""),
            })
        except Exception:
            pass
    return presets


def load_preset(name: str) -> dict:
    """Load a user preset and return the spec."""
    import json

    preset_path = _safe_path_for(PRESETS_DIR, name, ".json")
    if not preset_path.exists():
        raise GenerationError(f"Preset '{name}' not found")

    try:
        data = json.loads(preset_path.read_text())
        return data.get("spec", {})
    except Exception as e:
        raise GenerationError(f"Failed to load preset '{name}': {e}")


def save_preset(name: str, spec: dict, title: str = "", description: str = "") -> dict:
    """Save a user preset with metadata."""
    import json
    from datetime import datetime

    PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    preset_path = _safe_path_for(PRESETS_DIR, name, ".json")

    data = {
        "title": title or name,
        "description": description,
        "spec": spec,
        "saved": datetime.now().isoformat(),
    }

    try:
        preset_path.write_text(json.dumps(data, indent=2))
        return data
    except Exception as e:
        raise GenerationError(f"Failed to save preset '{name}': {e}")


def delete_preset(name: str) -> None:
    """Delete a user preset. No-op (not an error) if it doesn't exist."""
    preset_path = _safe_path_for(PRESETS_DIR, name, ".json")
    preset_path.unlink(missing_ok=True)


# The reserved preset name the app tries to boot into (docs/design-notes/
# ui-homework.md: "the home, or a user-defined home preset" instead of always
# the same hardcoded demo). Saving a preset under this name is how a user
# designates their home; it's just a preset like any other otherwise.
HOME_PRESET_NAME = "home"


def has_home_preset() -> bool:
    return _safe_path_for(PRESETS_DIR, HOME_PRESET_NAME, ".json").exists()


# Chord-progression presets: a lighter save format than the full-spec presets
# above — just a `keys` token string plus display metadata, for the standalone
# chord-recipes instrument (webapp/chords-frontend). Deliberately not a `spec`
# dict: this app never touches instrument/percussion/arrangement params.
# Stored in SQLite (progression_store.ProgressionStore); legacy *.json files
# in PROGRESSIONS_DIR are imported on first use.
PROGRESSIONS_DIR = REPO_ROOT / "presets" / "progressions"

_PROGRESSION_STORES: dict[Path, ProgressionStore] = {}
_PROGRESSION_STORES_LOCK = threading.Lock()


def _progression_store() -> ProgressionStore:
    """The store for the *current* PROGRESSIONS_DIR, created on first use.

    Resolved per call (not at import) so tests can repoint PROGRESSIONS_DIR
    at a temp directory; one store instance is cached per directory."""
    directory = PROGRESSIONS_DIR
    with _PROGRESSION_STORES_LOCK:
        store = _PROGRESSION_STORES.get(directory)
        if store is None:
            store = ProgressionStore(directory / "progressions.db",
                                     legacy_dir=directory)
            _PROGRESSION_STORES[directory] = store
        return store


def list_progressions() -> list[dict]:
    """List saved chord progressions with metadata."""
    return _progression_store().list()


def search_progressions(query: str = "", tag: str | None = None) -> list[dict]:
    """Search progressions by name/title/keys substring and/or exact tag."""
    return _progression_store().search(query, tag)


def load_progression(name: str) -> dict:
    """Load a saved chord progression."""
    data = _progression_store().load(slugify(name))
    if data is None:
        raise GenerationError(f"Progression '{name}' not found")
    return data


def save_progression(
    name: str,
    keys: str,
    title: str = "",
    tags: list[str] | None = None,
    tempo: int | None = None,
    voicing: str | None = None,
) -> dict:
    """Save a chord progression with metadata."""
    try:
        return _progression_store().save(slugify(name), keys, title=title,
                                         tags=tags, tempo=tempo,
                                         voicing=voicing)
    except Exception as e:
        raise GenerationError(f"Failed to save progression '{name}': {e}")


def delete_progression(name: str) -> None:
    """Delete a saved chord progression. No-op (not an error) if it doesn't exist."""
    _progression_store().delete(slugify(name))
