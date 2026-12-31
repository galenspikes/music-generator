"""Swing (off-beat timing warp) and pan-spread (per-voice CC10) engine params.

These are real generator parameters — they change the emitted MIDI, not just
the browser preview — so the tests assert on the serialized event stream.
"""

import pytest

from musicgen.events import Note, _swing_time, apply_swing, render_events
from musicgen.midiout import MidiOut, VOICE_PAN_POS


# --- swing --------------------------------------------------------------------

def _soprano_onsets(swing):
    """Beat-onset (in beats) of two soprano notes at 0.0 and the off-beat 0.5,
    read back after render_events applies the swing warp."""
    midi = MidiOut(120, None, split_stems=True)
    events = [Note(0.0, 0.5, "soprano", 60), Note(0.5, 0.5, "soprano", 62)]
    render_events(midi, events, swing_at=lambda beat: swing)
    midi.flush_to_end(1.0)
    ch0 = midi.chord_channels["soprano"]
    onsets, cursor = [], 0.0
    for tr in midi.mid.tracks:
        cursor = 0
        for msg in tr:
            cursor += msg.time
            if (msg.type == "note_on" and msg.velocity > 0
                    and msg.channel == ch0):
                onsets.append(round(cursor / midi.tpb, 4))
    return sorted(onsets)


def test_swing_helper_keeps_beat_boundaries():
    # Whole-beat positions are fixed points; only the interior "and" moves.
    assert _swing_time(0.0, 0.4) == 0.0
    assert _swing_time(1.0, 0.4) == 1.0
    assert _swing_time(2.0, 0.4) == 2.0


def test_swing_delays_the_offbeat():
    straight = _soprano_onsets(0.0)
    swung = _soprano_onsets(0.4)
    # on-beat note is unmoved; off-beat "and" is pushed later
    assert straight[0] == 0.0 and swung[0] == 0.0
    assert swung[1] > straight[1]
    # s=0.4 places the "and" at 0.5 + 0.4/3 of the beat
    assert swung[1] == pytest.approx(0.5 + 0.4 / 3, abs=1e-4)


def test_swing_zero_is_identity():
    assert _soprano_onsets(0.0) == [0.0, 0.5]


def test_notes_that_met_still_meet_where_the_swing_changes():
    # Eighths that tile eight beats, the swing changing on every one of them,
    # and one note held across the lot.
    amounts = [0.0, 0.5, 0.75, 0.1, 0.0, 0.0, 0.3, 0.0]
    eighths = [Note(i / 2, 0.5, "soprano", 60) for i in range(16)]
    held = Note(0.5, 6.0, "bass", 40)
    *swung, held = apply_swing([*eighths, held], lambda beat: amounts[min(int(beat), 7)])
    for before, after in zip(swung, swung[1:]):
        assert before.when + before.dur == pytest.approx(after.when)
    assert [n.when for n in swung[::2]] == list(range(8))
    assert [n.when % 1 for n in swung[1::2]] == pytest.approx([0.5 + s / 3 for s in amounts])
    assert (held.when, held.when + held.dur) == pytest.approx((0.5, 6.6))


def test_apply_swing_recomputes_durations():
    # start+end both warped so durations stay consistent with warped positions
    warped = apply_swing([Note(0.5, 0.5, "soprano", 60)], lambda beat: 0.4)
    when, dur = warped[0].when, warped[0].dur
    assert when == pytest.approx(0.5 + 0.4 / 3)
    assert when + dur == pytest.approx(1.0)  # lands exactly on the next beat


# --- pan ----------------------------------------------------------------------

def _pan_ccs(pan_spread):
    m = MidiOut(120, None, split_stems=True, pan_spread=pan_spread)
    out = {}
    for tr in m.mid.tracks:
        for msg in tr:
            if msg.type == "control_change" and msg.control == 10:
                out[msg.channel] = msg.value
    return out


def test_pan_spread_zero_emits_no_pan():
    assert _pan_ccs(0.0) == {}


def test_pan_spread_places_voices_across_the_field():
    ccs = _pan_ccs(1.0)
    m = MidiOut(120, None, split_stems=True)
    sop = m.chord_channels["soprano"]
    bass = m.chord_channels["bass"]
    # soprano hard right, bass hard left, all four present
    assert set(ccs) == {0, 1, 2, 3}
    assert ccs[sop] > 64 and ccs[bass] < 64
    assert ccs[sop] == 127 and ccs[bass] == 1


def test_pan_spread_scales_with_amount():
    wide = _pan_ccs(1.0)
    narrow = _pan_ccs(0.5)
    m = MidiOut(120, None, split_stems=True)
    sop = m.chord_channels["soprano"]
    # a narrower spread keeps the same side but sits closer to centre (64)
    assert 64 < narrow[sop] < wide[sop]


def test_pan_spread_clamped_and_ignored_without_stems():
    # ensemble (single channel) has no per-voice pan to emit
    m = MidiOut(120, None, split_stems=False, pan_spread=1.0)
    pans = [msg for tr in m.mid.tracks for msg in tr
            if msg.type == "control_change" and msg.control == 10]
    assert pans == []
    # out-of-range values are clamped on the way in
    assert MidiOut(120, None, pan_spread=5.0).pan_spread == 1.0


def test_voice_pan_positions_are_symmetric():
    assert VOICE_PAN_POS["soprano"] == -VOICE_PAN_POS["bass"]
    assert VOICE_PAN_POS["alto"] == -VOICE_PAN_POS["tenor"]


# --- wiring: arrangement + API surface ---------------------------------------

def test_arrangement_spec_carries_swing_and_pan():
    from musicgen import arrangement as arr
    raw = {"title": "t", "tempo": 120,
           "defaults": {"key": "C", "mode": "major", "swing": 0.3,
                        "pan_spread": 0.7},
           "sections": [{"name": "a", "repeat": 1, "keys": "C::maj"}]}
    spec = arr.build_spec(raw)
    assert spec.sections[0]["swing"] == 0.3 and spec.pan_spread == 0.7


def _offbeats(sections, **song):
    """Where in its beat each soprano off-beat of a song in eighths falls."""
    from musicgen import arrangement as arr
    spec = arr.build_spec({"sections": sections, **song})
    midi = arr.build_midi(spec)
    when, onsets = 0, []
    for msg in midi.chord_tracks["soprano"]:
        when += msg.time
        if msg.type == "note_on" and msg.velocity:
            onsets.append(when / midi.tpb)
    return [round(t % 1, 2) for t in onsets if t % 1]


def test_each_section_swings_by_its_own_amount():
    bar = {"keys": "C::maj7", "beats": 4}
    assert _offbeats([bar, {**bar, "swing": 0.5}, bar]) == [0.5] * 4 + [0.67] * 4 + [0.5] * 4
    # over the song's own, down to straight
    assert (_offbeats([bar, {**bar, "swing": 0}], defaults={"swing": 0.3})
            == [0.6] * 4 + [0.5] * 4)


def test_swing_half_is_triplet_swing():
    """0.5 put the "and" at 0.75, a dotted eighth and a sixteenth, though the setting, the
    swing feel and the docs all called it triplet swing. It is on the triplet now, and the
    dotted feel is 0.75, the top of the range."""
    bar = {"keys": "C::maj7", "beats": 4}
    assert _swing_time(0.5, 0.5) == pytest.approx(2 / 3)
    assert _offbeats([{**bar, "swing": 0.5}]) == [0.67] * 4
    assert _offbeats([{**bar, "swing": 0.75}]) == [0.75] * 4


def test_a_sections_feel_brings_its_swing():
    bar = {"keys": "C::maj7", "beats": 4}
    assert _offbeats([bar, {**bar, "feel": "swing"}]) == [0.5] * 4 + [0.67] * 4
    assert _offbeats([bar, {**bar, "feel": "tight"}], defaults={"feel": "swing"}) == (
        [0.67] * 4 + [0.5] * 4)
    assert _offbeats([{**bar, "feel": "swing", "swing": 0.2}]) == [0.57] * 4


def test_a_section_that_starts_mid_beat_swings_from_its_first_whole_beat():
    # 1.5 beats straight, then swung: beat 1 stays straight to its end.
    assert _offbeats([{"keys": "C::maj7, F::maj7, G::7", "repeat": 1},
                      {"keys": "C::maj7", "beats": 4, "swing": 0.5}]) == [
        0.5, 0.5, 0.67, 0.67, 0.67]


def test_api_schema_exposes_swing_and_pan():
    from musicgen.web import param_schema
    schema = {p["name"]: p for p in param_schema.parameter_schema()}
    assert schema["swing"]["group"] == "Feel"
    assert schema["swing"]["control"] == "knob"
    assert schema["pan_spread"]["max"] == 1


def test_api_song_pan_reaches_midi():
    import io
    import mido
    from musicgen.web import generator_api as api
    res = api.generate({"song": "tests/songs/tune.yml", "pan_spread": 0.8})
    mid = mido.MidiFile(file=io.BytesIO(res.midi))
    pan_channels = {msg.channel for tr in mid.tracks for msg in tr
                    if msg.type == "control_change" and msg.control == 10}
    assert pan_channels == {0, 1, 2, 3}
