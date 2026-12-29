"""A setting that can't change anything says so: each case below is measured, so
a take calls it idle (and the instrument greys it out) exactly when the music
comes out the same with and without it. The command line warns about the same
settings (test_music_generator.py)."""

import pytest

from musicgen.settings import SETTINGS
from musicgen.web import generator_api as api

BASE = {"keys": "C, F, G::7, A::min", "seconds": 8, "seed": 5, "chord_len": "w"}
DRUMS = {"perc_main": "qb,qc"}
FILL = ["sc,sc,sc,sc"]

# (what is already set, the setting added on top, whether it does nothing)
CASES = [
    ({}, {"bass_step": 0.25}, True),  # the bass follows the chord
    ({"bass_style": "walking"}, {"bass_step": 0.25}, False),
    ({"bass_style": "walking", "bass_lock_kick": True, **DRUMS}, {"bass_step": 0.25}, True),
    ({"bass_style": "walking"}, {"bass_lock_kick": True}, True),  # no kick to lock to
    ({"bass_style": "walking", **DRUMS}, {"bass_lock_kick": True}, False),
    ({"voicing": "dense"}, {"bass_style": "walking"}, True),
    ({"voicing": "dense"}, {"satb_style": "block"}, True),
    ({"voicing": "dense"}, {"pan_spread": 0.8}, True),
    ({"voicing": "dense"}, {"voice_instrument": ["bass=cello"]}, True),
    ({"satb_style": "block"}, {"counterpoint_step": 0.25}, True),
    ({"satb_style": "arpeggio"}, {"counterpoint_step": 0.25}, False),
    ({"satb_style": "arpeggio"}, {"counterpoint_suspension_prob": 0.9}, True),
    ({"satb_style": "counterpoint"}, {"counterpoint_suspension_prob": 0.9}, False),
    ({"satb_style": "counterpoint", "voicing": "dense"}, {"counterpoint_step": 0.25}, True),
    (DRUMS, {"perc_fill_rate": 0.5}, True),  # no fills to play
    (DRUMS, {"perc_interrupters": FILL}, True),  # a fill rate of 0
    ({"perc_fill_rate": 0.5}, {"perc_interrupters": FILL}, True),  # no drums
    ({**DRUMS, "perc_fill_rate": 0.5}, {"perc_interrupters": FILL}, False),
    (DRUMS, {"perc_intr_keys": ["funk:4/4:med"]}, True),
    ({**DRUMS, "perc_fill_rate": 0.5}, {"perc_intr_keys": ["funk:4/4:med"]}, False),
    ({**DRUMS, "perc_interrupters": FILL}, {"perc_fill_rate": "0.1:0.9"}, False),
    (DRUMS, {"perc_fill_rate": "0.1:0.9"}, True),  # no fills to play
    ({}, {"perc_ghost_rate": 0.8}, True),
    (DRUMS, {"perc_ghost_rate": 0.8}, False),
    (DRUMS, {"perc_ghost_note": "b"}, True),  # a ghost rate of 0
    ({}, {"perc_pocket": "c:0.03"}, True),
    (DRUMS, {"perc_pocket": "c:0.03"}, False),
    ({}, {"velocity_mode_drums": "human"}, True),
    ({}, {"chord_fill_rate": 0.5}, True),
    ({}, {"chord_interrupters": ["ec,er,sc"]}, True),
    ({"chord_interrupters": ["ec,er,sc"]}, {"chord_fill_rate": 0.5}, False),
    ({}, {"chords": ["sevenths"]}, False),
    ({"keys": "C::maj7, F::maj7"}, {"chords": ["sevenths"]}, True),  # no bare roots
    ({}, {"chords_order": "roundrobin"}, True),  # one family
    ({"chords": ["triads", "sevenths"]}, {"chords_order": "roundrobin"}, False),
]


@pytest.mark.parametrize("before, added, idle", CASES)
def test_a_take_calls_a_setting_idle_exactly_when_it_changes_nothing(before, added, idle):
    without = api.generate({**BASE, **before})
    with_it = api.generate({**BASE, **before, **added})
    name, = added
    assert (with_it.midi == without.midi, name in with_it.idle) == (idle, idle)
    assert (name in without.idle) == idle  # whatever its value: it can be greyed before it's set


def test_the_web_apps_full_spec_warns_about_nothing():
    """The instrument sends every control on every render, most at their defaults."""
    spec = {s.name: s.default for s in SETTINGS if s.rack}
    assert api.generate(spec).warnings == []


def test_an_idle_setting_says_what_is_missing_and_is_no_warning():
    take = api.generate({**BASE, "bass_step": 0.25})
    assert take.idle["bass_step"] == "does nothing while the bass style is follow"
    assert take.warnings == []


def test_out_of_range_is_still_a_warning():
    take = api.generate({**BASE, "swing": 5})
    assert take.warnings == ["swing: 5 is above the maximum, using 0.75."]


def test_a_song_has_no_idle_settings():
    """The instrument greys out what a song decides from the song itself."""
    take = api.generate({"song": "leaving-home", "bass_step": 0.25, "seconds": 8})
    assert take.idle == {}
