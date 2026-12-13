"""Tests for the engine-level seam: the disk-free builders extracted from
``main()`` so the CLI and the web API share one render path.

These pin the contract the web layer depends on — in-memory MIDI, no writes to
``output/`` — and guard the refactor that introduced them.
"""

import glob

import mido
import pytest

import music_generator as mg
from musicgen.errors import SpecError
from musicgen.flat_render import build_flat_midi
from musicgen.midiout import MidiOut
from musicgen.arrangement import resolve_defaults
from musicgen.params import (
    apply_arg_normalization, args_from_song_defaults, build_parser, song_overrides_from_args)
from musicgen.settings import SETTINGS


def _flat_args(**over):
    args = build_parser().parse_args([])
    args.keys = "C::maj7, A::min9, D::min7, G::13"
    args.seconds = 8
    args.bpm = 120
    for k, v in over.items():
        setattr(args, k, v)
    apply_arg_normalization(args)
    return args


def _notes(midifile):
    return [m for tr in midifile.tracks for m in tr
            if m.type == "note_on" and m.velocity > 0]


# --- build_parser --------------------------------------------------------------

def test_build_parser_exposes_core_flags():
    parser = build_parser()
    dests = {a.dest for a in parser._actions}
    for flag in ("keys", "random_roots", "full_progression", "chords", "bpm",
                 "instrument", "perc_main", "split_stems", "voicing", "seconds"):
        assert flag in dests


def test_build_parser_defaults_are_complete():
    # parse_args([]) must succeed (nothing required) and fill every dest.
    ns = build_parser().parse_args([])
    assert ns.random_roots is False
    assert ns.full_progression is False
    assert ns.split_stems is True  # set via set_defaults
    assert ns.bpm == 120


# --- MidiOut in-memory ---------------------------------------------------------

def test_midiout_to_bytes_is_valid_midi():
    midi, _meta = build_flat_midi(_flat_args())
    data = midi.to_bytes()
    assert data[:4] == b"MThd"
    # round-trips back through mido with notes
    parsed = mido.MidiFile(file=__import__("io").BytesIO(data))
    assert len(_notes(parsed)) > 0


def test_midiout_save_without_path_raises():
    out = MidiOut(120, None)
    with pytest.raises(ValueError):
        out.save()


# --- build_flat_midi -----------------------------------------------------------

def test_build_flat_midi_returns_midiout_and_meta():
    midi, meta = build_flat_midi(_flat_args())
    assert isinstance(midi, MidiOut)
    assert "chord_family_preview_first16" in meta
    assert "perc_stages_declared" in meta


def test_build_flat_midi_writes_nothing_to_output(tmp_path):
    before = set(glob.glob(str(mg.MIDI_DIR / "**" / "*.mid"), recursive=True))
    build_flat_midi(_flat_args())
    after = set(glob.glob(str(mg.MIDI_DIR / "**" / "*.mid"), recursive=True))
    assert before == after  # disk-free


def test_build_flat_midi_seeded_is_deterministic():
    import random
    random.seed(7)
    a = build_flat_midi(_flat_args(seconds=10))[0].to_bytes()
    random.seed(7)
    b = build_flat_midi(_flat_args(seconds=10))[0].to_bytes()
    assert a == b


def test_build_flat_midi_dense_merges_voices():
    midi, _ = build_flat_midi(_flat_args(voicing="dense"))
    # dense disables split stems -> a single melodic track (+ drums track)
    melodic = [t for t in midi.mid.tracks
               if any(m.type == "note_on" for m in t)]
    assert len(melodic) <= 2


# --- apply_arg_normalization ---------------------------------------------------

def test_normalization_counterpoint_forces_split_stems():
    args = build_parser().parse_args([])
    args.satb_style = "counterpoint"
    args.split_stems = False
    forced = apply_arg_normalization(args)
    assert args.split_stems is True
    assert forced is True


def test_normalization_dense_disables_split_stems():
    args = build_parser().parse_args([])
    args.voicing = "dense"
    args.split_stems = True
    apply_arg_normalization(args)
    assert args.split_stems is False


# --- SpecError: shared builders don't leak SystemExit into the platform --------

def test_build_flat_midi_bad_voice_instrument_raises_specerror():
    args = _flat_args(voice_instrument=["bogus"])  # missing VOICE=NAME
    with pytest.raises(SpecError):
        build_flat_midi(args)


def test_specerror_is_ordinary_exception_not_systemexit():
    # SystemExit derives from BaseException (not Exception); SpecError must be a
    # plain Exception so the API's `except Exception` catch-all classifies it.
    assert issubclass(SpecError, Exception)
    assert not issubclass(SpecError, SystemExit)


# --- song_overrides_from_args: one builder, two front-end semantics ------------

def test_song_overrides_include_all_forces_ui_values():
    args = build_parser().parse_args(
        ["--bpm", "111", "--instrument", "organ", "--no-perc"])
    ov = song_overrides_from_args(args, lambda *a: True)
    assert ov["tempo"] == 111
    assert ov["instrument"] == "organ"
    assert ov["perc"]["main"] == ""          # --no-perc -> explicit silence
    assert ov["bass"] == {"style": "follow", "step": 0.5, "lock_kick": False}


def test_song_overrides_none_set_preserves_yaml_defaults():
    args = build_parser().parse_args([])
    # CLI semantics: nothing the user set -> no overrides, YAML defaults win.
    assert song_overrides_from_args(args, lambda *a: False) == {}


def test_song_overrides_only_set_flag_contributes():
    args = build_parser().parse_args(["--bpm", "90"])
    only_bpm = lambda dest, *flags: dest == "bpm"  # noqa: E731
    ov = song_overrides_from_args(args, only_bpm)
    assert ov == {"tempo": 90}


def test_every_setting_a_song_has_can_override_it():
    args = build_parser().parse_args(
        ["--perc-main", "qk", "--perc-interrupters", "qc", "--counterpoint-step", "1"])
    ov = song_overrides_from_args(args, lambda dest: True)
    for setting in SETTINGS:
        if setting.song:
            place = ov
            for key in setting.song.split("."):
                assert key in place, setting.name
                place = place[key]


def test_a_setting_left_empty_does_not_override_the_song():
    # e.g. an API caller posting perc_interrupters: null
    args = build_parser().parse_args([])
    assert (args.perc_main, args.perc_interrupters) == (None, None)
    only = {"perc_main", "perc_interrupters"}
    assert song_overrides_from_args(args, lambda dest: dest in only) == {}


def test_every_song_override_has_a_song_value():
    # The web API overrides a song only where a control differs from the song's
    # own value, so a parameter song_overrides_from_args reads but
    # args_from_song_defaults doesn't state would clobber the song.
    read = set()
    args = build_parser().parse_args(
        ["--perc-main", "qk", "--perc-pocket", "c:0.1", "--voice-instrument", "bass=bass"])
    song_overrides_from_args(args, lambda dest: bool(read.add(dest)))
    assert {"bpm", "swing", "perc_pocket", "voice_instrument"} <= read
    assert read <= set(args_from_song_defaults(resolve_defaults({})))
