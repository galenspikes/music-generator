#!/usr/bin/env python3
# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Music Generator — the command-line front end.

Parses ``argv`` with :func:`params.build_parser`, resolves the spec, and
renders either a YAML song (:mod:`arrangement`) or the flat path
(:mod:`flat_render`), writing the ``.mid`` plus a sidecar manifest under
``output/{midi,audio,metadata}/<slug>/`` and updating the master catalog.
Nothing imports this module: it is the top of the dependency graph (see
``docs/explanation/architecture.md``). Audio rendering lives in
``render.py``.
"""
import json
import logging
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

from musicgen import arrangement
from musicgen.errors import SpecError, TokenSyntaxError
from musicgen.flat_render import build_flat_midi
from musicgen.params import (
    apply_arg_normalization, apply_vamp, build_parser, cli_set_predicate, resolve_keys_preset,
    song_overrides_from_args)
from musicgen.settings import clamp_settings
from musicgen.percussion.drum_map import set_active_drum_map

log = logging.getLogger("music_generator")

# --- output folders (relative to the repo root) ---
OUTPUT_DIR = Path(__file__).resolve().parent / "output"
AUDIO_DIR = OUTPUT_DIR / "audio"
META_DIR = OUTPUT_DIR / "metadata"
MIDI_DIR = OUTPUT_DIR / "midi"


def ensure_dirs():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    META_DIR.mkdir(parents=True, exist_ok=True)
    MIDI_DIR.mkdir(parents=True, exist_ok=True)


def write_manifest(out_path: str, args_ns) -> str:
    """Create/overwrite the args sidecar JSON and return its path."""
    sidecar = out_path.replace(".mid", ".args.json")

    # Predicted companion paths (mirror the slug subdir layout render.py uses:
    # output/{midi,audio,metadata}/<slug>/<base>.*)
    base_name = Path(out_path).stem
    slug = Path(out_path).parent.name
    audio_path = str(AUDIO_DIR / slug / f"{base_name}.wav")
    metadata_path = str(META_DIR / slug / f"{base_name}.json")

    data = {
        "generated_utc":
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "midi": out_path,
        "audio": audio_path,
        "metadata": metadata_path,
        "args": vars(args_ns),
        "file_catalog": {
            "midi_file": out_path,
            "audio_file": audio_path,
            "metadata_file": metadata_path,
            "args_file": sidecar,
            "base_name": base_name,
            "output_dir": str(OUTPUT_DIR),
            "midi_dir": str(MIDI_DIR),
            "audio_dir": str(AUDIO_DIR),
            "metadata_dir": str(META_DIR)
        }
    }
    with open(sidecar, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return sidecar


def append_manifest_fields(sidecar: str, extra: dict):
    """Safely merge extra fields into the sidecar JSON."""
    try:
        with open(sidecar, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data.update(extra or {})
    with open(sidecar, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def update_master_catalog(manifest_path: str):
    """Update the master catalog with a new song entry."""
    catalog_path = OUTPUT_DIR / "master_catalog.json"

    # Load existing catalog or create new one
    try:
        with open(catalog_path, "r", encoding="utf-8") as f:
            catalog = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        catalog = {"songs": [], "last_updated": None}
    # Guard against a malformed/legacy catalog missing the expected shape.
    if not isinstance(catalog, dict) or not isinstance(catalog.get("songs"), list):
        catalog = {"songs": [], "last_updated": None}

    # Load the manifest data
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except Exception:
        return  # Skip if manifest can't be read

    # Add song entry
    song_entry = {
        "base_name": manifest.get("file_catalog", {}).get("base_name", "unknown"),
        "generated_utc": manifest.get("generated_utc", "unknown"),
        "manifest_file": manifest_path,
        "midi_file": manifest.get("midi", ""),
        "audio_file": manifest.get("audio", ""),
        "metadata_file": manifest.get("metadata", ""),
        "args": manifest.get("args", {}),
        "keys": manifest.get("args", {}).get("keys", ""),
        "bpm": manifest.get("args", {}).get("bpm", 0),
        "seconds": manifest.get("args", {}).get("seconds", 0),
        "instrument": manifest.get("args", {}).get("instrument", ""),
        "out": manifest.get("args", {}).get("out", "")
    }

    # Add to catalog (avoid duplicates)
    existing = next((s for s in catalog["songs"]
                     if s.get("manifest_file") == manifest_path), None)
    if not existing:
        catalog["songs"].append(song_entry)
        catalog["last_updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        # Keep only last 100 songs to prevent catalog from growing too large
        if len(catalog["songs"]) > 100:
            catalog["songs"] = catalog["songs"][-100:]

        # Write updated catalog
        with open(catalog_path, "w", encoding="utf-8") as f:
            json.dump(catalog, f, indent=2)


def ts_filename(stem: str) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    base = stem if stem else "out"
    return f"{base}_{ts}.mid"


def resolve_out_path(out_arg: str | None, default_slug: str) -> str:
    """Build output/midi/<slug>/<timestamp>.mid, making the dir. <slug> is the
    --out value (unless it's empty/the default 'out'), else default_slug."""
    slug = out_arg if (out_arg and out_arg != "out") else default_slug
    subdir = MIDI_DIR / slug
    subdir.mkdir(parents=True, exist_ok=True)
    return str(subdir / ts_filename(slug))


def warn_if_overwriting(out_path: str, overwrite_ok: bool = False) -> bool:
    """Warn when ``out_path`` already exists and is about to be clobbered.

    Timestamped filenames make this rare (same slug, same second), but it can
    bite scripted runs. Pass ``overwrite_ok=True`` (the ``--overwrite`` flag)
    to acknowledge and silence the warning. Returns True if the path existed.
    """
    exists = Path(out_path).exists()
    if exists and not overwrite_ok:
        log.warning(
            f"Output file already exists and will be overwritten: {out_path} "
            "(pass --overwrite to silence this warning)")
        print(f"WARNING: overwriting existing file {out_path} "
              "(pass --overwrite to silence)", file=sys.stderr)
    return exists


def main():
    """CLI entry point. Owns only the front-end concerns — parse argv, turn a
    bad spec or token (:class:`SpecError`, :class:`TokenSyntaxError`) into a
    clean argparse exit — and delegates the actual orchestration to
    :func:`_run`."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = build_parser()
    args = ap.parse_args()
    try:
        return _run(ap, args)
    except (SpecError, TokenSyntaxError) as exc:
        ap.error(str(exc))  # standard argparse: usage + message, exit 2


def _run(ap, args):
    """The CLI's whole run, after parsing: resolve presets/drum map/seed,
    then either render a YAML song via :mod:`arrangement` (honouring only
    CLI flags the user actually set) or build the flat-mode MIDI in-process
    (:func:`build_flat_midi`), writing the .mid plus its sidecar manifest
    under ``output/``. Returns a process exit code. Raises
    :class:`SpecError` for bad specs — ``main`` turns that into exit 2."""
    start_time = datetime.now()
    log.info("Starting music generation")

    is_set = cli_set_predicate(ap, args)
    apply_vamp(args, is_set)

    preset_used = resolve_keys_preset(args)

    ensure_dirs()

    if args.perc_lib:
        set_active_drum_map(args.perc_lib)
    else:
        set_active_drum_map(None)

    for warning in clamp_settings(args):
        log.warning(f"WARNING: {warning}")
    counterpoint_forced_split = apply_arg_normalization(args)

    if args.seed is not None:
        random.seed(args.seed)

    # ----- arrangement (song file) path -----
    if args.song:
        default_slug = Path(args.song).stem
        song_out = resolve_out_path(args.out, default_slug)
        # Only override a song's YAML defaults with a flag the user actually
        # set; otherwise argparse defaults (--bpm 120, --chord-length e, ...)
        # would silently clobber the authored arrangement.
        arr_overrides = song_overrides_from_args(args, is_set)
        warn_if_overwriting(song_out, args.overwrite)
        spec = arrangement.load_spec(
            args.song,
            vel_mode_chords=args.velocity_mode_chords,
            vel_mode_drums=args.velocity_mode_drums,
            overrides=arr_overrides)
        for warning in spec.warnings:
            log.warning(f"WARNING: {warning}")
        arrangement.render(spec, song_out, stems=args.stems)
        log.info(f"Wrote {song_out}")
        print(f"Wrote {song_out}")
        if args.stems:
            print(f"Wrote stems alongside {song_out}")
        return 0

    # ----- output path + sidecar JSON -----
    out_path = resolve_out_path(args.out, "out")
    sidecar_path = write_manifest(out_path, args)
    update_master_catalog(sidecar_path)

    midi, meta = build_flat_midi(args)

    append_manifest_fields(
        sidecar_path, {
            "chord_families_passed": args.chords,
            "chord_family_order": args.chords_order,
            "chord_family_preview_first16":
                meta["chord_family_preview_first16"],
            "keys_preset": preset_used,
            "satb_style": args.satb_style,
            "split_stems": args.split_stems,
            "voice_instruments": args.voice_instrument,
            "bass_style": args.bass_style,
            "bass_step": args.bass_step,
            "counterpoint_step": args.counterpoint_step,
            "counterpoint_suspension_prob": args.counterpoint_suspension_prob,
            "counterpoint_anticipation_prob": args.counterpoint_anticipation_prob,
            "counterpoint_forced_split": counterpoint_forced_split
        })
    append_manifest_fields(
        sidecar_path, {
            "perc_stages_declared": meta["perc_stages_declared"],
            "perc_fill_curve": meta["perc_fill_curve"],
        })

    warn_if_overwriting(out_path, args.overwrite)
    midi.save(out_path)
    if args.stems:
        if args.split_stems:
            midi.write_stems(out_path)
        else:
            log.warning(
                "--stems has no effect without split stems "
                "(all voices share one channel); ignoring.")

    # music_generator.py is MIDI-only; audio rendering/preview lives in render.py.
    print(f"Wrote {out_path}")
    if args.stems and args.split_stems:
        print(f"Wrote stems alongside {out_path}")

    # Log completion
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()
    log.info(f"Music generation completed in {duration:.3f}s")


if __name__ == "__main__":
    main()
