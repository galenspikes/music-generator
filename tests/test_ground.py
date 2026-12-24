"""ground: the home every render starts from (docs/explanation/stasis-and-function.md).

The controllability audit's acceptance test: with nothing asked for, the engine
plays exactly the home (one Cmaj7, held at a straight eighth-note pulse on an
e-piano at 120 bpm, voiced once, no drums) and nothing else. And every place
that has a default reads it from musicgen.ground.
"""

import dataclasses
import io
from collections import defaultdict

import mido
import pytest

from musicgen.arrangement import BASE_DEFAULTS
from musicgen.ground import HOME, STARTER_CHART, GroundState, blank_song, new_groove
from musicgen.instruments import resolve_instrument
from musicgen.notes import DRUM_CH
from musicgen.params import build_parser
from musicgen.settings import SETTINGS
from musicgen.song_schema import check_song
from musicgen.web import generator_api as api


def _render(spec: dict) -> mido.MidiFile:
    return mido.MidiFile(file=io.BytesIO(api.generate(spec).midi))


def _stacks(mid: mido.MidiFile) -> dict[int, set[tuple[int, int]]]:
    """onset tick -> {(channel, note)} struck there."""
    stacks = defaultdict(set)
    for track in mid.tracks:
        t = 0
        for msg in track:
            t += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                stacks[t].add((msg.channel, msg.note))
    return stacks


# --- the home, heard -----------------------------------------------------------------

def test_nothing_asked_for_is_exactly_the_home():
    mid = _render({"seconds": 8})
    stacks = _stacks(mid)
    assert sorted(stacks) == [i * mid.ticks_per_beat // 2 for i in range(32)]  # eighths
    distinct = {frozenset(stack) for stack in stacks.values()}
    assert len(distinct) == 1                                  # one voicing, held
    (stack,) = distinct
    assert {note % 12 for _ch, note in stack} == {0, 4, 7, 11}  # Cmaj7, root included
    assert all(ch != DRUM_CH for ch, _note in stack)            # no drums


def test_the_home_is_on_the_e_piano_at_120_bpm():
    mid = _render({"seconds": 2})
    programs = {m.program for tr in mid.tracks for m in tr
                if m.type == "program_change" and m.channel != DRUM_CH}
    tempos = {m.tempo for tr in mid.tracks for m in tr if m.type == "set_tempo"}
    assert programs == {resolve_instrument("epiano")}
    assert tempos == {mido.bpm2tempo(120)}


def test_the_home_leaves_nothing_to_chance():
    assert _render({"seconds": 4, "seed": 1}).tracks == _render({"seconds": 4, "seed": 2}).tracks


@pytest.mark.parametrize("keys", ["", "   ", None])
def test_an_empty_chart_holds_the_home_chord(keys):
    assert _render({"seconds": 2, "keys": keys}).tracks == _render({"seconds": 2}).tracks


def test_a_chart_replaces_only_the_chord():
    stacks = _stacks(_render({"seconds": 2, "keys": "D::min7"}))
    assert {n % 12 for s in stacks.values() for _ch, n in s} == {2, 5, 9, 0}
    assert len(stacks) == 8


# --- one definition --------------------------------------------------------------------

def test_the_cli_defaults_are_the_home():
    args = build_parser().parse_args([])
    for field in ("instrument", "bpm", "chord_len", "voicing", "satb_style",
                  "bass_style", "perc_fill_rate", "chord_fill_rate"):
        assert getattr(args, field) == getattr(HOME, field), field
    # unset chords and drums mean the home's: read where they are used
    assert (args.keys, args.perc_main, args.perc_interrupters) == (None, None, None)


def test_the_song_defaults_are_the_home():
    assert BASE_DEFAULTS["instrument"] == HOME.instrument
    assert BASE_DEFAULTS["tempo"] == HOME.bpm
    assert BASE_DEFAULTS["chord_length"] == HOME.chord_len
    assert BASE_DEFAULTS["satb"] == HOME.satb_style
    assert BASE_DEFAULTS["bass"]["style"] == HOME.bass_style
    perc = BASE_DEFAULTS["perc"]
    assert (perc["main"] or "", perc["interrupters"] or [], perc["fill_rate"]) == (
        HOME.perc_main, list(HOME.perc_interrupters), HOME.perc_fill_rate)


def test_the_home_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        HOME.bpm = 90
    assert HOME == GroundState()


# --- where something new starts ---------------------------------------------------------

def test_a_new_groove_names_only_settings_and_leaves_the_rest_at_home():
    groove = new_groove()
    assert set(groove) <= {setting.name for setting in SETTINGS}
    assert groove["keys"] == STARTER_CHART
    assert groove is not new_groove()  # a fresh copy each time


def test_a_new_groove_sets_nothing_that_does_nothing():
    """Every take of "+ New" once warned that chords_order does nothing."""
    take = api.generate({**new_groove(), "seconds": 4})
    assert take.warnings == []
    assert not set(new_groove()) & set(take.idle)


def test_a_new_groove_has_drums_and_left_home():
    stacks = _stacks(_render({**new_groove(), "seconds": 4}))
    assert any(ch == DRUM_CH for stack in stacks.values() for ch, _note in stack)


def test_the_blank_song_is_a_good_song_on_the_starter_chart():
    song = blank_song()
    assert check_song(song) == (song, [])
    assert [section["keys"] for section in song["sections"]] == [STARTER_CHART]
    assert song is not blank_song()


def test_the_blank_song_sets_no_melody():
    """An empty `melody` isn't the same as none: it silences a melody from the defaults."""
    assert ["melody" in section for section in blank_song()["sections"]] == [False]
