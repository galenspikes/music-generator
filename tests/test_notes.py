"""musicgen.notes: note names and pitch classes, key names, durations,
ChordDef, and the four voices' ranges, channels and register helpers."""

import dataclasses

import pytest

from musicgen.errors import EmptyTokenError, InvalidKeyError
from musicgen.notes import (ALTO_RANGE, BASS_RANGE, CHORD_CH, DRUM_CH, DUR_MAP, LEAD_CH,
                            NOTE_TO_PC, SOP_RANGE, TENOR_RANGE, VOICE_ORDER, VOICE_RANGE_MAP,
                            ChordDef, clamp_to_range, nearest_in_register, parse_key_name, pc)


# --- notes and keys -----------------------------------------------------------------

@pytest.mark.parametrize("names, expected", [
    (("C", "B#"), 0), (("C#", "Db"), 1), (("D",), 2), (("D#", "Eb"), 3),
    (("E", "Fb"), 4), (("F", "E#"), 5), (("F#", "Gb"), 6), (("G",), 7),
    (("G#", "Ab"), 8), (("A",), 9), (("A#", "Bb"), 10), (("B", "Cb"), 11),
])
def test_every_spelling_has_its_pitch_class(names, expected):
    assert {NOTE_TO_PC[n] for n in names} == {pc(n) for n in names} == {expected}
    assert {v for v in NOTE_TO_PC.values()} == set(range(12))


def test_pc_rejects_an_unknown_name():
    with pytest.raises(KeyError):
        pc("H")


@pytest.mark.parametrize("name, expected", [
    ("C", (0, False)), ("G", (7, False)), ("Eb", (3, False)), ("F#", (6, False)),
    ("Gm", (7, True)), ("Bbm", (10, True)), ("F#m", (6, True)),
    ("E♭", (3, False)), ("C♯m", (1, True)),   # unicode accidentals
    ("  Am  ", (9, True)),
])
def test_parse_key_name(name, expected):
    assert parse_key_name(name) == expected


@pytest.mark.parametrize("bad, error", [
    ("", EmptyTokenError), ("   ", EmptyTokenError),
    ("H", InvalidKeyError), ("Cmaj", InvalidKeyError), ("c", InvalidKeyError),
    ("Gmin", InvalidKeyError),  # only a bare 'm' marks minor here
])
def test_parse_key_name_rejects_what_it_cannot_read(bad, error):
    with pytest.raises(error):
        parse_key_name(bad)


def test_durations_halve_from_whole_to_32nd():
    assert list(DUR_MAP.items()) == [("w", 4.0), ("h", 2.0), ("q", 1.0), ("e", 0.5),
                                       ("s", 0.25), ("t", 0.125)]


# --- chords ------------------------------------------------------------------------

def test_a_chord_def_is_an_immutable_value():
    chord = ChordDef(root_pc=0, pcs=(0, 4, 7))
    assert (chord.bass_pc, chord.label) == (None, None)
    assert chord == ChordDef(0, (0, 4, 7)) and len({chord, ChordDef(0, (0, 4, 7))}) == 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        chord.root_pc = 1


# --- voices and registers -------------------------------------------------------------

def test_the_four_voices_have_overlapping_ranges_from_high_to_low():
    assert VOICE_ORDER == ("soprano", "alto", "tenor", "bass")
    ranges = [VOICE_RANGE_MAP[v] for v in VOICE_ORDER]
    assert ranges == [SOP_RANGE, ALTO_RANGE, TENOR_RANGE, BASS_RANGE]
    for (lo_hi, hi_hi), (lo_lo, hi_lo) in zip(ranges, ranges[1:]):
        assert lo_lo < lo_hi < hi_lo < hi_hi   # each voice sits a little lower


def test_the_channels():
    assert (CHORD_CH, LEAD_CH, DRUM_CH) == (0, 4, 9)


@pytest.mark.parametrize("note, expected", [
    (54, 54), (48, 48), (60, 60),        # in range, boundaries included
    (30, 54), (6, 54),                   # up by octaves
    (80, 56), (104, 56),                 # down by octaves
])
def test_clamp_to_range_moves_by_octaves(note, expected):
    assert clamp_to_range(note, 48, 60) == expected


@pytest.mark.parametrize("target, expected", [
    (60, 60), (48, 48), (72, 72),   # in the register: unchanged
    (10, 58), (29, 53), (40, 52),   # below it: its lowest octave inside
    (73, 61), (90, 66), (100, 64),  # above it: its highest octave inside
])
def test_nearest_in_register_stays_in_the_register(target, expected):
    assert nearest_in_register(target, 48, 72) == expected
    assert expected % 12 == target % 12


@pytest.mark.parametrize("target, expected", [(42, 66), (66, 66), (69, 57)])
def test_a_register_too_narrow_for_the_pitch_class_gets_its_nearest_octave(target, expected):
    # F# (and A) don't fit in 60..64: the result is the octave closest to it.
    assert nearest_in_register(target, 60, 64) == expected
