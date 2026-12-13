#!/usr/bin/env python3
# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Music Generator — the command-line front end.

Parses ``argv`` with :func:`params.build_parser`, resolves the spec, and
renders a YAML song or a groove (:mod:`groove`) through :mod:`arrangement`,
writing ``output/midi/<slug>/<take>.mid`` and, next to it, a record of how it
was made (``<take>.args.json``). Nothing imports this module: it is the top of
the dependency graph (see ``docs/explanation/architecture.md``). Audio
rendering lives in ``render.py``.
"""
import json
import logging
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

from musicgen import arrangement
from musicgen.errors import SpecError, TokenSyntaxError
from musicgen.groove import groove_spec
from musicgen.params import (
    apply_arg_normalization, apply_vamp, build_parser, cli_set_predicate, resolve_keys_preset,
    song_overrides_from_args)
from musicgen.settings import clamp_settings
from musicgen.percussion.drum_map import load_drum_map_from

log = logging.getLogger("music_generator")

MIDI_DIR = Path(__file__).resolve().parent / "output" / "midi"


def write_record(midi_path: str, settings: dict) -> str:
    """Write how a take was made next to it, and return the file's path."""
    path = Path(midi_path).with_suffix(".args.json")
    path.write_text(json.dumps({
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "midi": midi_path,
        "args": settings,
    }, indent=2), encoding="utf-8")
    return str(path)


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
        ap.exit(2, f"{ap.prog}: error: {exc}\n")  # argparse's own, less the page of usage


def _run(ap, args):
    """The CLI's whole run, after parsing: settle the settings, then render the
    song or groove they describe and write it with its record. Raises
    :class:`SpecError` for bad specs — ``main`` turns that into exit 2."""
    is_set = cli_set_predicate(ap, args)
    apply_vamp(args, is_set)
    resolve_keys_preset(args)
    warnings = clamp_settings(args)
    apply_arg_normalization(args)
    picked_seed = args.seed is None
    if picked_seed:
        args.seed = random.randrange(1_000_000)
    rng = random.Random(args.seed)

    if args.song:
        # Only a flag the user set overrides the song: the parser's defaults
        # (--bpm 120, --chord-len e, ...) would clobber what it says.
        piece = arrangement.load_spec(
            args.song,
            vel_mode_chords=args.velocity_mode_chords,
            vel_mode_drums=args.velocity_mode_drums,
            overrides=song_overrides_from_args(args, is_set),
            no_perc=args.no_perc,
            library=args.perc_lib)
        slug = Path(args.song).stem
        settings = {name: value for name, value in vars(args).items() if is_set(name)}
    else:
        piece = groove_spec(args, rng=rng)
        slug = "out"
        settings = vars(args)
    for warning in warnings + piece.warnings:
        log.warning(f"WARNING: {warning}")
    stems = args.stems and piece.split_stems
    if args.stems and not stems:
        log.warning("--stems has no effect without split stems "
                    "(all voices share one channel); ignoring.")

    out_path = resolve_out_path(args.out, slug)
    warn_if_overwriting(out_path, args.overwrite)
    drum_map = load_drum_map_from(args.perc_lib)
    arrangement.render(piece, out_path, stems=stems, rng=rng, drum_map=drum_map)
    write_record(out_path, settings)
    if picked_seed:
        log.info(f"Seed: {args.seed} (--seed {args.seed} plays this take again)")

    # render.py reads this line to find the take.
    print(f"Wrote {out_path}")
    if stems:
        print(f"Wrote stems alongside {out_path}")


if __name__ == "__main__":
    main()
