# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Generation for the web app: a JSON spec in, MIDI and its metadata out, in
memory. The seam the web backend (``webapp/backend/app.py``) builds on:

    generate(spec)       -> GenerationResult   (midi bytes + tracks + warnings)
    validate(spec)       -> ValidationResult   (does this parse? what's wrong?)
    generate_song(doc)   -> GenerationResult   (an in-memory song document)

It drives the same shared, disk-free builders as the CLI, one code path per
mode: ``build_flat_midi`` (the ostinato loop) and ``song_overrides_from_args``
(the arrangement override dict; the CLI and the API pass different
``include`` predicates). Every failure leaves as a classified
:class:`GenerationError`. Generation is safe to run concurrently without a
lock: every request gets its own drum map and (when seeded) its own
``random.Random``, and the engine's remaining process-global caches are
read-only and lock-protected. See tests/test_concurrency.py.

Its neighbours, which the backend imports directly: :mod:`param_schema`
(spec ↔ CLI flags, the UI's parameter list), :mod:`results` (the result
types), :mod:`generation_errors` (error classification), :mod:`token_inspect`
(the editors' token descriptions) and :mod:`storage` (songs, presets, demos).
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import tempfile
from pathlib import Path

from musicgen import arrangement
from musicgen import errors
from musicgen.errors import SpecError
from musicgen.flat_render import build_flat_midi
from musicgen.web.generation_errors import GenerationError, classified, classified_exc
from musicgen.web.param_schema import namespace_from_spec
from musicgen.params import (
    apply_arg_normalization, apply_vamp, resolve_keys_preset, song_overrides_from_args)
from musicgen.percussion.drum_map import DEFAULT_PERC_LIB, load_drum_map_from
from musicgen.web.results import (
    GenerationResult, ValidationResult, result_from_bytes, result_from_midi)


_LOG = logging.getLogger(__name__)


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
            err = classified(str(exc))
        _log_failure(spec, err, exc)
        if err is exc:
            raise
        raise err from exc
    except errors.TokenSyntaxError as exc:  # typed DSL errors: exact classification
        err = classified_exc(exc)
        _log_failure(spec, err, exc)
        raise err from exc
    except SpecError as exc:  # invalid spec (bad voice-instrument, …)
        err = classified_exc(exc)
        _log_failure(spec, err, exc)
        raise err from exc
    except SystemExit as exc:  # argparse guard rails
        err = classified(str(exc) or "invalid arguments")
        _log_failure(spec, err, exc)
        raise err from exc
    except Exception as exc:  # surface a readable message to the UI
        err = classified(f"{type(exc).__name__}: {exc}")
        _log_failure(spec, err, exc)
        raise err from exc
    _LOG.info("generation ok spec=%s mode=%s duration=%.2fs",
              _spec_hash(spec), result.mode, result.duration_seconds)
    return result


# Resource bounds for the web boundary (the UI advertises 4–600s and
# 40–300bpm via param_schema.PARAM_ANNOTATIONS; these are the hard caps behind them).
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
    # spec dict directly rather than through namespace_from_spec.
    song_yaml_text = spec.get("song_yaml")
    args = namespace_from_spec(spec)
    # --vamp: the literal "hold this chord" shorthand. A flag counts as set
    # when the caller put it in the spec (the webapp hides vamp, so this is
    # for API callers sending e.g. {"vamp": "C::maj7"}).
    apply_vamp(args, lambda dest: dest in spec)

    resolve_keys_preset(args)

    apply_arg_normalization(args)
    # Per-request context: a private drum map and (when seeded) a private
    # Random. random.Random(seed) yields the same stream random.seed(seed)
    # did, so seeded output is byte-identical to the old global-seeding path.
    drum_map = load_drum_map_from(
        Path(args.perc_lib) if args.perc_lib else DEFAULT_PERC_LIB)
    rng = random.Random(args.seed) if args.seed is not None else None

    # ----- arrangement (YAML song): renders to disk; round-trip a temp file -----
    if args.song or song_yaml_text:
        # Forward every UI param as an override so changes (bpm, instrument, …)
        # take effect. Unlike the CLI — which forwards only flags the user set,
        # to preserve a song's authored defaults — every web control carries an
        # explicit value, so the include predicate is always true. Params
        # load_song() doesn't extract (chords, chords_order) keep the YAML's own
        # defaults.
        arr_overrides = song_overrides_from_args(args, lambda dest: True)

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
        return result_from_bytes(data, "song")

    # ----- flat (chord progression) -----
    _check_bounds(args)  # songs use their own section lengths; flat only
    midi, _meta = build_flat_midi(args, rng=rng, drum_map=drum_map)
    if args.full_progression:
        result_mode = "full-progression"
    elif args.random_roots or not args.keys:
        result_mode = "random-roots"
    else:
        result_mode = "progression"
    return result_from_midi(midi, float(args.seconds), result_mode)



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
        song_spec = arrangement.build_spec(
            raw, vel_mode_chords="human", vel_mode_drums="human")
        drum_map = load_drum_map_from(DEFAULT_PERC_LIB)
        with tempfile.TemporaryDirectory(prefix="mg_song_") as tmp:
            out = str(Path(tmp) / "song.mid")
            arrangement.render(song_spec, out, drum_map=drum_map)
            data = Path(out).read_bytes()
        return result_from_bytes(data, "song")
    except GenerationError:
        raise
    except errors.TokenSyntaxError as exc:
        raise classified_exc(exc) from exc
    except Exception as exc:
        raise classified(f"{type(exc).__name__}: {exc}") from exc
