"""--vamp: the literal "just hold this chord" call (literal-mode-workflow-audit).

The audit's triggering request — 30 s, 120 bpm, straight eighths of Cmaj7 on
an electric piano, no changes — must be one line, and must come out *exactly*
that: one identical stack on every hit, root included, nothing added.
"""

import doctest
import glob
import io
import shutil
import sys
from collections import defaultdict

import mido
import pytest

from musicgen.web import generator_api as api
from musicgen.web import generation_errors
from musicgen.web import param_schema
import music_generator as mg
from musicgen.params import apply_vamp, build_parser, cli_set_predicate

DRUM_CH = 9


def _stacks(mid: mido.MidiFile) -> dict:
    """onset tick -> set of (channel, note) sounding at that onset."""
    stacks = defaultdict(set)
    for track in mid.tracks:
        t = 0
        for msg in track:
            t += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                stacks[t].add((msg.channel, msg.note))
    return stacks


def _api_midi(spec: dict) -> mido.MidiFile:
    return mido.MidiFile(file=io.BytesIO(api.generate(spec).midi))


def test_apply_vamp_doctest():
    runner = doctest.DocTestRunner()
    for test in doctest.DocTestFinder().find(
            apply_vamp, "apply_vamp", globs={"apply_vamp": apply_vamp}):
        runner.run(test)
    assert runner.tries > 0 and runner.failures == 0


def test_audit_request_is_one_identical_full_stack():
    mid = _api_midi({"vamp": "C::maj7", "chord_len": "e", "bpm": 120,
                     "seconds": 30, "instrument": "epiano"})
    assert mid.length == pytest.approx(30.0)
    stacks = _stacks(mid)
    assert len(stacks) == 120                       # straight eighths, 30 s @ 120
    distinct = {frozenset(n for _ch, n in v) for v in stacks.values()}
    assert len(distinct) == 1                       # frozen voicing: no wobble
    (stack,) = distinct
    assert {n % 12 for n in stack} == {0, 4, 7, 11}  # C E G B — root included
    assert all(ch != DRUM_CH for v in stacks.values() for ch, _n in v)


def test_explicit_settings_override_vamp_defaults():
    mid = _api_midi({"vamp": "D::min7, G::7", "perc_main": "eb,eg,er,eg",
                     "satb_style": "block", "seconds": 8, "seed": 1})
    channels = {ch for v in _stacks(mid).values() for ch, _n in v}
    assert DRUM_CH in channels                      # asked-for drums play


def test_vamp_equal_to_keys_is_fine():
    api.generate({"vamp": "C::maj7", "keys": "C::maj7", "seconds": 2})


@pytest.mark.parametrize("extra", [
    {"keys": "F::maj7"},
    {"random_roots": True},
    {"full_progression": True},
    {"keys_preset": "anything"},
    {"song": "songs/kiss.yml"},
])
def test_vamp_conflicts_are_rejected(extra):
    with pytest.raises(generation_errors.GenerationError, match="--vamp"):
        api.generate({"vamp": "C::maj7", "seconds": 2, **extra})


def test_vamp_hidden_from_web_controls():
    names = {p["name"] for p in param_schema.parameter_schema()}
    assert "vamp" not in names and "keys" in names


def test_cli_set_predicate_counts_explicit_default_values():
    ap = build_parser()
    argv = ["--vamp", "C::maj7", "--satb-style", "block"]  # block is the default
    args = ap.parse_args(argv)
    is_set = cli_set_predicate(ap, args, argv)
    assert is_set("satb_style") and is_set("vamp")
    assert not is_set("no_perc")
    apply_vamp(args, is_set)
    assert args.satb_style == "block"               # explicit choice kept
    assert args.no_perc is True and args.keys == "C::maj7"


def test_cli_vamp_end_to_end():
    slug = "_itest_vamp_cli"
    out = mg.MIDI_DIR / slug
    shutil.rmtree(out, ignore_errors=True)
    old = sys.argv
    sys.argv = ["music_generator.py", "--vamp", "C::maj7", "--seconds", "4",
                "--no-play", "--out", slug]
    try:
        mg.main()
        (path,) = glob.glob(str(out / "*.mid"))
        distinct = {frozenset(n for _c, n in v)
                    for v in _stacks(mido.MidiFile(path)).values()}
        assert len(distinct) == 1
    finally:
        sys.argv = old
        shutil.rmtree(out, ignore_errors=True)
