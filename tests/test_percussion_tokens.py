"""The percussion token language (percussion_tokens): one token
``<duration><drum letters>[modifiers]``, comma-separated patterns, grid
quantisation, chord-interrupter motifs and pocket specs.

These pin the grammar documented in docs/reference/token-grammar.md: run them
whenever a parser changes."""

import pytest

from errors import EmptyTokenError, InvalidDrumLetterError, InvalidDurationError
from percussion_map import get_drum_map
from percussion_tokens import (GRID_STEP, PercHit, parse_chord_interrupters,
                               parse_many_patterns, parse_pattern, parse_pocket_spec,
                               parse_single_token, quantize_to_grid)

DM = get_drum_map()
KICK, SNARE, CLOSED_HAT = DM["b"], DM["c"], DM["g"]


def notes(hits):
    return [h.note for h in hits]


# --- one token ----------------------------------------------------------------

@pytest.mark.parametrize("token, beats", [
    ("wb", 4.0), ("hb", 2.0), ("qb", 1.0), ("eb", 0.5), ("sb", 0.25), ("tb", 0.125),
    ("Qb", 1.0),  # the duration letter is case-insensitive
])
def test_the_first_letter_is_the_duration(token, beats):
    assert parse_single_token(token)[0] == beats


def test_a_rest_has_no_hits():
    assert parse_single_token("er") == (0.5, [])


def test_each_letter_is_a_hit_in_order():
    beats, hits = parse_single_token("qbc g")  # spaces are ignored
    assert beats == 1.0
    assert notes(hits) == [KICK, SNARE, CLOSED_HAT]


def test_a_hit_defaults_to_no_modifiers():
    _, (hit,) = parse_single_token("qb")
    assert hit == PercHit(note=KICK, vel_offset=0, probability=1.0, flam=None,
                          timing_offset=0.0)


def test_letters_come_from_the_drum_map_given():
    assert notes(parse_single_token("qx", {"x": 99})[1]) == [99]


@pytest.mark.parametrize("modifier, field, value", [
    ("vel+10", "vel_offset", 10), ("vel=10", "vel_offset", 10),
    ("vel-5", "vel_offset", -5), ("vel=-5", "vel_offset", -5),
    ("prob0.5", "probability", 0.5), ("prob=0.7", "probability", 0.7),
    ("prob2", "probability", 1.0), ("prob=-1", "probability", 0.0),  # clamped
    ("flam0.1", "flam", 0.1), ("flam=0.125", "flam", 0.125),
    ("to0.05", "timing_offset", 0.05), ("to+0.05", "timing_offset", 0.05),
    # Parses, but early nudges aren't played: MidiOut.drums_block clamps to 0.
    ("to-0.05", "timing_offset", -0.05),
])
def test_modifiers_set_one_field_of_the_hit(modifier, field, value):
    _, (hit,) = parse_single_token(f"qb[{modifier}]")
    assert getattr(hit, field) == pytest.approx(value)


def test_modifiers_combine_and_apply_to_their_letter_only():
    _, (kick, snare) = parse_single_token("qb[vel=10, prob=0.8, flam=0.125]c")
    assert (kick.vel_offset, kick.probability, kick.flam) == (10, pytest.approx(0.8), 0.125)
    assert snare == PercHit(note=SNARE)


def test_empty_modifier_blocks_and_items_are_allowed():
    assert parse_single_token("qb[]")[1] == [PercHit(note=KICK)]
    assert parse_single_token("qb[vel+1,,prob0.5]")[1] == [
        PercHit(note=KICK, vel_offset=1, probability=0.5)]


@pytest.mark.parametrize("bad, error", [
    ("", EmptyTokenError),
    ("q", InvalidDurationError),        # a duration with nothing to play
    ("zz", InvalidDurationError),       # not a duration letter
    ("q9", InvalidDrumLetterError),     # not in the drum map
    ("qb[bad]", ValueError),            # unknown modifier
    ("qb[vel", ValueError),             # unclosed block
    ("q[vel+1]", ValueError),           # a block without a letter
    ("qb[vel]", ValueError), ("qb[velx]", ValueError),
    ("qb[probx]", ValueError),
    ("qb[flamx]", ValueError), ("qb[flam-0.1]", ValueError),
    ("qb[to]", ValueError), ("qc[tobogus]", ValueError),
])
def test_malformed_tokens_raise(bad, error):
    with pytest.raises(error):
        parse_single_token(bad)


# --- patterns -------------------------------------------------------------------

def test_a_pattern_is_its_comma_separated_tokens():
    assert parse_pattern("qb, ec ,er") == [(1.0, [PercHit(note=KICK)]),
                                           (0.5, [PercHit(note=SNARE)]),
                                           (0.5, [])]


def test_commas_inside_modifier_blocks_do_not_split_tokens():
    pattern = parse_pattern("qb[vel+10,prob0.5]cg, er, qb")
    assert [beats for beats, _ in pattern] == [1.0, 0.5, 1.0]
    first = pattern[0][1]
    assert notes(first) == [KICK, SNARE, CLOSED_HAT]
    assert (first[0].vel_offset, first[0].probability) == (10, 0.5)


def test_empty_items_are_skipped():
    assert parse_pattern("") == []
    assert len(parse_pattern(",,qb, ,")) == 1


def test_parse_many_patterns_parses_each_item():
    many = parse_many_patterns(["qb", "qc,qr", ""])
    assert [len(p) for p in many] == [1, 2, 0]


# --- the grid -------------------------------------------------------------------

def test_quantize_splits_tokens_into_32nd_slots_with_the_hit_on_the_first():
    quantized = quantize_to_grid(parse_pattern("eb, sb, tb"))  # 8th + 16th + 32nd
    assert GRID_STEP == 0.125
    assert [step for step, _ in quantized] == [0.125] * 7       # 4 + 2 + 1 slots
    assert [bool(h) for _, h in quantized] == [True, False, False, False, True, False, True]


def test_quantize_never_drops_a_short_token():
    quantized = quantize_to_grid([(0.01, [PercHit(note=KICK)])])
    assert len(quantized) == 1 and quantized[0][1]


def test_quantize_skips_empty_durations():
    assert quantize_to_grid([]) == []
    assert quantize_to_grid([(0.0, [PercHit(note=KICK)]), (-1.0, [])]) == []


# --- chord interrupters ---------------------------------------------------------

def test_chord_interrupters_are_chord_or_rest_per_duration():
    assert parse_chord_interrupters(["ec, er ,sc", "wc"]) == [
        [(0.5, "c"), (0.5, "r"), (0.25, "c")], [(4.0, "c")]]


@pytest.mark.parametrize("bad, match", [
    ("xc", "Bad chord interrupter"), ("qx", "must end with c/r"), ("q", "must end with c/r"),
])
def test_bad_chord_interrupters_raise(bad, match):
    with pytest.raises(ValueError, match=match):
        parse_chord_interrupters([bad])


# --- pocket specs ---------------------------------------------------------------

def test_a_pocket_spec_maps_drum_notes_to_delays():
    assert parse_pocket_spec("c:0.03, b:0.01") == {SNARE: 0.03, KICK: 0.01}
    assert parse_pocket_spec("") == {}


@pytest.mark.parametrize("bad, error", [
    ("zz:0.03", InvalidDrumLetterError),  # not a drum letter
    ("c=0.03", ValueError),               # wrong separator
    ("c:fast", ValueError),               # not a number
    ("c:-0.02", ValueError),              # early nudges aren't supported
])
def test_bad_pocket_specs_raise(bad, error):
    with pytest.raises(error):
        parse_pocket_spec(bad)
