# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Generation for the web app: a JSON spec in, MIDI and its metadata out, in
memory. The seam the web backend (``webapp/backend/app.py``) builds on:

    generate(spec)       -> GenerationResult   (midi bytes + tracks + warnings)

It drives the same shared, disk-free builders as the CLI, one code path per
way to say what to play: ``groove_spec`` for a groove, ``build_spec`` for a song
(with ``song_overrides_from_args``, where the CLI and the API pass different
``include`` predicates). ``arrangement.build_midi`` renders either. Every failure leaves as a classified
:class:`GenerationError`. Generation is safe to run concurrently without a
lock: every request gets its own drum map and (when seeded) its own
``random.Random``, and the engine's remaining process-global caches are
read-only and lock-protected. See tests/test_concurrency.py.

Its neighbours, which the backend imports directly: :mod:`param_schema`
(spec ↔ CLI flags, the UI's parameter list), :mod:`results` (the result
types), :mod:`generation_errors` (error classification), :mod:`token_inspect`
(the editors' token descriptions) and :mod:`storage` (songs, presets).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import shlex
from datetime import datetime


from musicgen import arrangement
from musicgen import errors
from musicgen.errors import SpecError
from musicgen.groove import groove_spec
from musicgen.web.generation_errors import GenerationError, classified, classified_exc
from musicgen.web.param_schema import namespace_from_spec, song_values
from musicgen.params import (
    apply_arg_normalization, apply_vamp, song_overrides_from_args)
from musicgen.percussion.drum_map import load_drum_map_from
from musicgen.settings import SETTINGS, clamp_settings, idle_reasons
from musicgen.song_schema import check_song
from musicgen.web.storage import StorageError, slugify, song_file, song_text
from musicgen.web.results import GenerationResult, result_from_bytes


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
    drum map + RNG), so requests run in parallel without a lock — see tests/test_concurrency.py.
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


def _song_text(ref: str) -> str:
    try:
        return song_file(ref).read_text(encoding="utf-8")
    except StorageError as exc:  # deleted, or a user song from another device
        raise GenerationError(
            f"{exc}.", error_type="invalid_song", code="ERR_SONG_003",
            suggestion="Load a song from the Library, or press + New to start a groove.") from exc


def _settled(spec: dict) -> tuple[argparse.Namespace, list[str], dict[str, str]]:
    """A spec's settings as the engine reads them, every number inside its limits:
    (the settings, a warning for each number moved, why each control of a groove
    can't change it). Settings that can't change a groove are greyed out in the
    instrument, not warned about; a song's are left out, since the instrument greys
    out what a song decides itself."""
    args = namespace_from_spec(spec)
    # --vamp: the literal "hold this chord" shorthand. A flag counts as set
    # when the caller put it in the spec (the webapp hides vamp, so this is
    # for API callers sending e.g. {"vamp": "C::maj7"}).
    apply_vamp(args, lambda dest: dest in spec)
    warnings = clamp_settings(args)
    idle = {} if (args.song or spec.get("song_yaml")) else idle_reasons(args)
    apply_arg_normalization(args)
    return args, warnings, idle


def _rack_changes(spec: dict, args: argparse.Namespace, raw: dict) -> dict:
    """What the rack changes of the song ``raw``, in a song's terms: every control
    set to something other than what the song itself sets it to. The instrument
    posts every control on every render, so being in the spec doesn't mean the
    user touched it."""
    own = namespace_from_spec(song_values(raw))

    def changed(dest: str) -> bool:
        return dest in spec and getattr(args, dest) != getattr(own, dest)
    return song_overrides_from_args(args, changed)


def song_as_it_plays(spec: dict, title: str | None = None,
                     heard_with: str | None = None) -> tuple[str, str]:
    """The song a spec plays, as a song file that plays the same on the command line:
    ``(file name, text)``.

    The rack's changes are written into it (:func:`arrangement.with_overrides`) and a
    form is written out as its sections, as the Song tab shows it; a form set going by
    a rule stays a rule, and the comment's seed draws this take's form again. What a song file
    can't hold, the settings that change a song from outside it (the seed, the
    touch, the drums switch), is in a comment at the top: the command that plays
    this take. ``title`` names a song that has none; ``heard_with`` is a SoundFont
    other than the default, which the comment then names.
    """
    args, _warnings, _idle = _settled(spec)
    raw = arrangement.parse_song(spec.get("song_yaml") or _song_text(args.song))
    check_song(raw, args.perc_lib)
    song = arrangement.form_as_sections(arrangement.with_overrides(raw, _rack_changes(spec, args, raw)))
    if not song.get("title"):
        song = {"title": title or "Untitled song", **song}
    # what it plays last: its sections, then its layers
    song = {**{k: v for k, v in song.items() if k not in ("sections", "layers")},
            **{k: song[k] for k in ("sections", "layers") if k in song}}
    file_name = f"{slugify(str(song['title'])) or 'song'}.yml"
    flags = []
    # those a song file can't hold, as they are now, the seed first
    for setting in sorted(SETTINGS, key=lambda setting: setting.name != "seed"):
        value = getattr(args, setting.name, None)
        if setting.with_song and value not in (None, False):
            flags.append(setting.option if value is True else f"{setting.option} {shlex.quote(str(value))}")
    day = datetime.now()
    lines = [f"# Written by Capricorn's web instrument, {day:%B} {day.day}, {day.year}, as it played there.",
             f"# This take: venv/bin/python music_generator.py --song {file_name} {' '.join(flags)}"]
    if heard_with:
        lines.append(f"# Heard with the SoundFont {heard_with}; the command line plays "
                     "MuseScore General unless given --sf2.")
    return file_name, "\n".join(lines) + "\n" + song_text(song)


def _generate_impl(spec: dict) -> GenerationResult:
    """The generation pipeline behind :func:`generate` (which owns error
    classification and boundary logging): spec → argparse namespace →
    per-request context (drum map, RNG) → what to play, a song or a groove →
    GenerationResult.

    It is hermetic: the drum map is loaded per request and the RNG
    is a private ``random.Random`` when a seed is given, so a request
    neither reads nor mutates process-global engine state — which is what
    makes lock-free concurrent generation safe.
    """
    # Raw song YAML text (e.g. from the Song editor) — an alternative
    # to args.song's file path so the webapp never has to write the edited
    # song anywhere durable. Not an argparse flag, so pulled from the raw
    # spec dict directly rather than through namespace_from_spec.
    song_yaml_text = spec.get("song_yaml")
    args, warnings, idle = _settled(spec)
    # Per-request context: a private drum map and (when seeded) a private
    # Random. random.Random(seed) yields the same stream random.seed(seed)
    # did, so seeded output is byte-identical to the old global-seeding path.
    drum_map = load_drum_map_from(args.perc_lib)
    rng = random.Random(args.seed) if args.seed is not None else None

    # ----- a song -----
    if args.song or song_yaml_text:
        raw = arrangement.parse_song(song_yaml_text or _song_text(args.song))
        check_song(raw, args.perc_lib)  # before reading its values
        piece = arrangement.build_spec(
            raw, vel_mode_chords=args.velocity_mode_chords,
            vel_mode_drums=args.velocity_mode_drums,
            overrides=_rack_changes(spec, args, raw),
            no_perc=args.no_perc,
            library=args.perc_lib,
            rng=rng)
        return _render(piece, "song", warnings, rng, drum_map, idle)

    # ----- a groove -----
    if args.full_progression:
        mode = "full-progression"
    elif args.random_roots:
        mode = "random-roots"
    else:
        mode = "progression"
    piece = groove_spec(args, rng=rng)
    return _render(piece, mode, warnings, rng, drum_map, idle)


def _render(piece: arrangement.SongSpec, mode: str, warnings: list[str],
            rng, drum_map: dict[str, int], idle: dict[str, str]) -> GenerationResult:
    midi = arrangement.build_midi(piece, rng=rng, drum_map=drum_map)
    result = result_from_bytes(midi.to_bytes(), mode)
    result.warnings.extend(piece.warnings + warnings)
    result.idle = idle
    if mode == "song":
        result.sections = arrangement.played_sections(piece)
    return result
