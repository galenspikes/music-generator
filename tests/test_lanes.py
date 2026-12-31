"""lanes: a section's settings -> its events, one builder per lane, shared by
grooves and songs."""

import random
from dataclasses import replace

import pytest

from musicgen.composition import build_progression
from musicgen.events import CHORDS, BlockChord, DenseChord, DrumHits, Note, Program, Rest
from musicgen.lanes import Drums, Lead, Melody, Section, VoiceLeading, build_section
from musicgen.percussion.timeline import PercStage
from musicgen.percussion.tokens import parse_pattern

KICK, SNARE = 36, 38
SECTION = Section(
    beats=8.0,
    chords=build_progression(["C::maj7", "F::maj7"], ["triads"], "roundrobin", max_chords=2),
    chord_len=2.0, satb_style="block", bass_style="follow", bass_step=1.0, bass_lock_kick=False,
    counterpoint_step=0.5, suspension_prob=0.0, anticipation_prob=0.0,
    drums=Drums(main=parse_pattern("qb,qc,er,eb,qc")))


def play(section=SECTION, start=0.0, voices=VoiceLeading(), seed=1):
    return build_section(section, start, voices, random.Random(seed))[0]


def voice(events, name):
    return [(e.when, e.dur, e.pitch) for e in events if isinstance(e, Note) and e.voice == name]


def drum_starts(events, note):
    return [e.when for e in events if isinstance(e, DrumHits) and any(h.note == note for h in e.hits)]


def test_a_chord_is_four_voices_on_their_own_channels():
    events = play()
    for name in ("soprano", "alto", "tenor", "bass"):
        assert [(when, dur) for when, dur, _ in voice(events, name)] == [
            (0.0, 2.0), (2.0, 2.0), (4.0, 2.0), (6.0, 2.0)]


def test_a_groove_strikes_a_chord_as_one_event():
    events = play(replace(SECTION, block_chords=True))
    assert [e.when for e in events if isinstance(e, BlockChord)] == [0.0, 2.0, 4.0, 6.0]
    assert not [e for e in events if isinstance(e, Note)]


def test_dense_sounds_every_chord_tone():
    chords = [e for e in play(replace(SECTION, dense=True)) if isinstance(e, DenseChord)]
    assert [(e.when, e.dur) for e in chords] == [(0.0, 2.0), (2.0, 2.0), (4.0, 2.0), (6.0, 2.0)]
    assert {n % 12 for n in chords[0].notes} == {0, 4, 7, 11}


def test_dense_follows_the_chord_interrupters():
    broken = replace(SECTION, chord_motifs=[[(0.5, "c", False), (0.5, "r", False), (1.0, "c", False)]],
                     chord_fill_rate=1.0)
    four_voices, dense = play(replace(broken, block_chords=True)), play(replace(broken, dense=True))
    when = [(e.when, e.dur) for e in dense if isinstance(e, DenseChord)]
    assert when == [(e.when, e.dur) for e in four_voices if isinstance(e, BlockChord)]
    assert when[:3] == [(0.0, 0.5), (1.0, 1.0), (2.0, 0.5)]
    rests = [e for e in dense if isinstance(e, Rest) and e.lane == CHORDS]
    assert [(e.when, e.dur) for e in rests] == [(0.5, 0.5), (2.5, 0.5), (4.5, 0.5), (6.5, 0.5)]


def test_a_melody_has_the_sopranos_channel_to_itself():
    with_tune = play(replace(SECTION, dense=True, melody=Melody("q1 q3")))
    assert {e.voices for e in with_tune if isinstance(e, DenseChord)} == {("alto", "tenor", "bass")}
    assert voice(with_tune, "soprano")


def test_a_closing_fill_is_the_current_stages():
    snares, kicks = parse_pattern("qc"), parse_pattern("qb")
    stages = [PercStage(4.0, kicks), PercStage(4.0, kicks, (snares,))]
    drums = Drums(main=[], stages=stages, closing_fill=2.0)
    assert drum_starts(play(replace(SECTION, drums=drums)), SNARE) == [6.0, 7.0]
    in_the_first = replace(SECTION, beats=4.0, drums=drums)    # it has no fills: its main plays on
    assert drum_starts(play(in_the_first), KICK) == [0.0, 1.0, 2.0, 3.0]


@pytest.mark.parametrize("block_chords", [False, True])
@pytest.mark.parametrize("dense", [False, True])
def test_start_moves_the_whole_section(block_chords, dense):
    section = replace(SECTION, block_chords=block_chords, dense=dense,
                      melody=Melody("q1 q3"), lead=Lead(65, "q1 q5", 0.5, 0.0, "high"))
    assert play(section, start=16.0) == [
        replace(e, when=e.when + 16.0) for e in play(section)]


def test_the_voices_lead_on_into_the_next_section():
    _events, voices = build_section(SECTION, rng=random.Random(1))
    soprano, bass = voice(_events, "soprano")[-1][2], voice(_events, "bass")[-1][2]
    assert voices == VoiceLeading(soprano, bass)


def test_the_bass_lane_can_read_the_drums():
    events = play(replace(SECTION, bass_style="root", bass_lock_kick=True))
    assert [when for when, _, _ in voice(events, "bass")] == drum_starts(events, KICK)


@pytest.mark.parametrize("block_chords", [False, True])
def test_a_melody_takes_the_sopranos_place(block_chords):
    events = play(replace(SECTION, block_chords=block_chords, key="C", mode="major",
                          melody=Melody("h1 h3")))
    assert [(when, pitch % 12) for when, _, pitch in voice(events, "soprano")] == [
        (0.0, 0), (2.0, 4), (4.0, 0), (6.0, 4)]
    assert len(voice(events, "alto")) == 4


def test_a_lead_plays_over_the_full_harmony():
    events = play(replace(SECTION, lead=Lead(65, None, 0.5, 0.0, "high")))
    assert Program(0.0, "lead", 65) in events
    assert voice(events, "lead") and len(voice(events, "soprano")) == 4


@pytest.mark.parametrize("fills, note", [
    ([parse_pattern("ec,ec")], SNARE),  # a fill pattern, back to back
    (None, KICK),                       # none to choose from: the main pattern, restarted
])
def test_a_closing_fill_replaces_the_end(fills, note):
    drums = Drums(main=parse_pattern("hb,hr"), fills=fills, closing_fill=1.0)
    events = play(replace(SECTION, drums=drums))
    assert drum_starts(events, KICK)[:2] == [0.0, 4.0]
    assert [when for when in drum_starts(events, note) if when >= 7.0][0] == 7.0


def test_a_closing_fill_needs_a_groove():
    drums = Drums(main=[], fills=[parse_pattern("ec,ec")], closing_fill=4.0)
    assert not [e for e in play(replace(SECTION, drums=drums)) if isinstance(e, DrumHits)]
