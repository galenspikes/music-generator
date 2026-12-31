#!/usr/bin/env python3
# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Capricorn — the command-line front end.

Parses ``argv`` with :func:`params.build_parser`, resolves the spec, and
renders a YAML song or a groove (:mod:`groove`) through :mod:`arrangement`,
writing ``output/midi/<slug>/<take>.mid`` and, next to it, a record of how it
was made (``<take>.args.json``). With ``--wav`` it also writes
``output/audio/<slug>/<take>.wav`` through :mod:`sound`, as the web instrument
plays it; ``--play`` plays the take, and ``--port`` sends it to a MIDI port
(:mod:`midiport`). Nothing imports this module: it is the top
of the dependency graph (see ``docs/explanation/architecture.md``).
"""
import json
import logging
import random
from datetime import datetime, timezone
from pathlib import Path

import mido

import midiport
import sound
from musicgen import arrangement
from musicgen.errors import SpecError, TokenSyntaxError
from musicgen.groove import groove_spec
from musicgen.params import (
    apply_arg_normalization, apply_vamp, build_parser, cli_set_predicate,
    song_overrides_from_args)
from musicgen.settings import clamp_settings, idle_settings
from musicgen.percussion.drum_map import load_drum_map_from

log = logging.getLogger("music_generator")

MIDI_DIR = Path(__file__).resolve().parent / "output" / "midi"
AUDIO_DIR = Path(__file__).resolve().parent / "output" / "audio"


def write_record(midi_path: str, settings: dict, audio: dict | None = None) -> str:
    """Write how a take was made next to it, and return the file's path."""
    path = Path(midi_path).with_suffix(".args.json")
    path.write_text(json.dumps({
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "midi": midi_path,
        "args": settings,
        **({"audio": audio} if audio else {}),
    }, indent=2, default=str), encoding="utf-8")
    return str(path)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")


def take_name(out_arg: str | None, default_slug: str) -> str:
    """The name takes are filed under: ``--out``, unless it's empty or the default
    'out', else ``default_slug``. Raises :class:`SpecError` for a path."""
    name = out_arg if (out_arg and out_arg != "out") else default_slug
    if Path(name).name != name or "\\" in name or name in (".", ".."):
        raise SpecError(f"--out takes a name, not a path: {name!r}. "
                        "Takes go to output/midi/NAME/.")
    return name


def new_take(out_arg: str | None, default_slug: str) -> str:
    """A new, empty file for a take, ``output/midi/<name>/<name>_<UTC time>.mid``. A
    second take in the same second gets ``_2``, then ``_3``: no take replaces
    another, even when several are made at once."""
    name = take_name(out_arg, default_slug)
    folder = MIDI_DIR / name
    folder.mkdir(parents=True, exist_ok=True)
    stem, count = f"{name}_{_now()}", 1
    while True:
        path = folder / (f"{stem}.mid" if count == 1 else f"{stem}_{count}.mid")
        try:
            path.open("x").close()  # claims the name, so no other take can have it
            return str(path)
        except FileExistsError:
            count += 1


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
        ap.error(str(exc))


def _run(ap, args):
    """The CLI's whole run, after parsing: settle the settings, then render the
    song or groove they describe and write it with its record. Raises
    :class:`SpecError` for bad specs — ``main`` turns that into exit 2."""
    is_set = cli_set_predicate(ap, args)
    apply_vamp(args, is_set)
    warnings = clamp_settings(args) + idle_settings(args, song=bool(args.song))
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
            library=args.perc_lib,
            rng=rng)
        slug = Path(args.song).stem
        settings = {name: value for name, value in vars(args).items() if is_set(name)}
    else:
        piece = groove_spec(args, rng=rng)
        slug = "out"
        settings = vars(args)
    take_name(args.out, slug)  # a path in --out stops it here, before anything is fetched
    for warning in warnings + piece.warnings:
        log.warning(f"WARNING: {warning}")
    stems = args.stems and piece.split_stems
    if args.stems and not stems:
        log.warning("--stems has no effect without split stems "
                    "(all voices share one channel); ignoring.")
    wav = args.wav
    font = None
    if args.port and args.play:
        raise SpecError("--port and --play can't play together yet: --port sends the take "
                        "to whatever listens on the port, which makes its sound.")
    port = midiport.find_port(args.port, midiport.output_names()) if args.port else None
    if wav or args.play:  # before anything is written, so a missing tool stops it
        sound.find_fluidsynth()
        if wav and args.normalize:
            sound.find_ffmpeg()
        font, problem = sound.choose_font(args.sf2, piece.soundfont)
        if problem:
            log.warning(f"WARNING: {problem}")

    out_path = new_take(args.out, slug)
    drum_map = load_drum_map_from(args.perc_lib)
    midis = arrangement.render(piece, out_path, stems=stems, rng=rng, drum_map=drum_map)
    for midi in midis:  # the mix, then each stem
        print(f"Wrote {midi}")
    audio = write_audio(midis, font, args.normalize) if wav else None
    write_record(out_path, settings, audio)
    if picked_seed:
        log.info(f"Seed: {args.seed} (--seed {args.seed} plays this take again)")
    if args.play:
        print(f"Playing {Path(out_path).name}")
        sound.play(out_path, font)
    if port:
        print(f"Playing {Path(out_path).name} to {port} (Ctrl+C stops it)")
        try:
            midiport.play(out_path, port)
        except KeyboardInterrupt:
            print("Stopped.")
            raise SystemExit(130) from None


def write_audio(midis: list[str], font: Path, normalize: bool) -> dict:
    """Each MIDI file as a WAV in ``output/audio/<slug>/``, the mix first. Normalizing
    gives every file the mix's volume change, so the stems keep its balance."""
    folder = AUDIO_DIR / Path(midis[0]).parent.name
    folder.mkdir(parents=True, exist_ok=True)
    wavs = [folder / Path(midi).with_suffix(".wav").name for midi in midis]
    # 16-bit stereo: a long take with stems is gigabytes, and minutes to render.
    size = len(wavs) * mido.MidiFile(midis[0]).length * sound.SETTINGS["synth.sample-rate"] * 4
    print(f"Rendering {len(wavs)} WAV file{'s' if len(wavs) > 1 else ''}, about "
          + (f"{size / 1e9:.1f} GB." if size >= 1e9 else f"{max(1, round(size / 1e6))} MB."))
    for midi, wav in zip(midis, wavs):
        sound.render_wav(midi, wav, font)
    gain = sound.normalize_gain(*sound.loudness(wavs[0])) if normalize else 0.0
    for wav in wavs:
        if gain:
            sound.change_volume(wav, gain)
        print(f"Wrote {wav}")
    if normalize:
        print(f"Normalized to {sound.TARGET_LUFS:g} LUFS ({gain:+.1f} dB)")
    return {"wav": [str(w) for w in wavs], "soundfont": str(font),
            **({"normalized_db": round(gain, 2)} if normalize else {})}


if __name__ == "__main__":
    main()
