"""A setting that can't change anything says so: each case below is measured, so
the warning appears exactly when the music comes out the same with and without
the setting."""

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
    ({**DRUMS, "perc_interrupters": FILL}, {"perc_fill_curve": "0.1:0.9"}, True),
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
def test_a_setting_warns_exactly_when_it_changes_nothing(before, added, idle):
    without = api.generate({**BASE, **before})
    with_it = api.generate({**BASE, **before, **added})
    name, = added
    said = [w for w in with_it.warnings if w.startswith(f"{name} does nothing")]
    assert (with_it.midi == without.midi, bool(said)) == (idle, idle)


def test_the_web_apps_full_spec_warns_about_nothing():
    """The instrument sends every control on every render, most at their defaults."""
    spec = {s.name: s.default for s in SETTINGS if s.rack}
    assert api.generate(spec).warnings == []


def test_the_warning_says_what_is_missing():
    warnings = api.generate({**BASE, "bass_step": 0.25}).warnings
    assert warnings == ["bass_step does nothing while the bass style is follow."]
