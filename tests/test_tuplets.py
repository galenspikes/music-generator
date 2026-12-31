"""Tuplets in a song: ``[…]=d`` in a melody, the drums and a chord rhythm, swing leaving
them alone, fractions of a beat like ``"2/3"``, and landing exactly where they should."""

import random
from io import BytesIO

import mido
import pytest

from musicgen import arrangement as A
from musicgen.song_schema import check_song

MELODY_CH, DRUM_CH = 0, 9


def _song(defaults=None, **section):
    return {"defaults": {"tempo": 60, **(defaults or {})},
            "sections": [{"name": "a", "keys": "C::maj7", "beats": 4, "chord_length": "w",
                          **section}]}


def _midi(song) -> mido.MidiFile:
    assert check_song(song)[1] == []                 # nothing moved or warned about
    raw = A.build_midi(A.build_spec(song), random.Random(1)).to_bytes()
    return mido.MidiFile(file=BytesIO(raw))


def _notes(mid: mido.MidiFile, channel: int) -> list[tuple[int, int]]:
    """A channel's notes as (start tick, end tick), in order."""
    held: dict[int, list[int]] = {}
    out = []
    for track in mid.tracks:
        now = 0
        for msg in track:
            now += msg.time
            if getattr(msg, "channel", None) != channel or msg.type not in ("note_on", "note_off"):
                continue
            if msg.type == "note_on" and msg.velocity:
                held.setdefault(msg.note, []).append(now)
            elif held.get(msg.note):
                out.append((held[msg.note].pop(0), now))
    return sorted(out)


def _starts(mid, channel) -> list[float]:
    return sorted({start / mid.ticks_per_beat for start, _ in _notes(mid, channel)})


THIRDS = [0.0, 1 / 3, 2 / 3, 1.0, 4 / 3, 5 / 3]


def test_swing_leaves_a_tuplet_alone_and_swings_the_eighths_around_it():
    mid = _midi(_song({"swing": 0.5}, melody="[e1 e2 e3]=q [e1 e2 e3]=q e1 e2 e3 e4",
                      perc={"main": "[eb,eb,eb]=q,[eb,eb,eb]=q,eb,eb,eb,eb"}))
    tick = 1 / mid.ticks_per_beat
    swung = [2.0, 2 + 2 / 3, 3.0, 3 + 2 / 3]  # swing 0.5 puts the offbeat on the triplet
    for channel in (MELODY_CH, DRUM_CH):
        starts = _starts(mid, channel)
        assert starts == pytest.approx(THIRDS + swung, abs=tick), channel


def test_a_chord_rhythm_in_triplets_is_not_swung_either():
    mid = _midi(_song({"swing": 0.5}, chord_interrupters=["[ec,ec,ec]=q*4"],
                      chord_fill_rate=1, satb="block"))
    starts = _starts(mid, 1)
    assert starts[:6] == pytest.approx(THIRDS, abs=1 / mid.ticks_per_beat)


def test_six_hundred_triplets_end_on_the_tick_of_beat_six_hundred():
    mid = _midi(_song(beats=600, melody="[e1 e2 e3]=q", chord_interrupters=["[ec,ec,ec]=q"],
                      chord_fill_rate=1, satb="block", perc={"main": "[eb,eb,eb]=q"}))
    end = 600 * mid.ticks_per_beat
    for channel in (MELODY_CH, 1, DRUM_CH):
        notes = _notes(mid, channel)
        assert len({start for start, _ in notes}) == 1800, channel   # no sliver at the end
        assert max(stop for _, stop in notes) <= end, channel
        assert max(start for start, _ in notes) == round(end - mid.ticks_per_beat / 3), channel
    assert max(stop for _, stop in _notes(mid, MELODY_CH)) == end


@pytest.mark.parametrize("where", ["chord_length", "bass", "counterpoint"])
def test_a_fraction_of_a_beat_plays_as_its_decimal(where):
    def song(value):
        steps = {"chord_length": {"chord_length": value},
                 "bass": {"bass": {"style": "walking", "step": value}},
                 "counterpoint": {"satb": "counterpoint", "counterpoint": {"step": value}}}
        return _song(**{"beats": 8, "keys": "C::maj7, F::maj7, G::7", **steps[where]})

    assert _midi(song("2/3")).tracks
    assert A.build_midi(A.build_spec(song("2/3")), random.Random(1)).to_bytes() == \
        A.build_midi(A.build_spec(song(2 / 3)), random.Random(1)).to_bytes()


def test_a_fraction_is_kept_as_written_and_moved_inside_its_limits():
    checked, warnings = check_song(_song(chord_length="2 / 3", bass={"step": "1/100"}))
    section = checked["sections"][0]
    assert section["chord_length"] == "2/3"
    assert section["bass"]["step"] == 0.0625
    assert warnings == ["Section 'a': bass.step: 0.01 is below the minimum, using 0.0625."]


def test_the_leads_motif_and_a_layers_melody_and_drums_take_tuplets_too():
    song = {**_song({"swing": 0.5}, lead={"motif": "[e1 e3 e5]=q h5"}),
            "layers": [{"name": "bells", "steps": [{"beats": 4, "melody": "[e1 e3 e5]=q e1 e2"}]},
                       {"name": "hand", "steps": [{"beats": 4,
                                                   "perc": {"main": "[eb,eb,eb,eb,eb]=q,eb,eb"}}]}]}
    mid = _midi(song)
    tick = 1 / mid.ticks_per_beat
    lead, bells = 4, 5
    assert _starts(mid, lead)[:4] == pytest.approx([0, 1 / 3, 2 / 3, 1], abs=tick)
    assert _starts(mid, bells)[:5] == pytest.approx([0, 1 / 3, 2 / 3, 1, 1 + 2 / 3], abs=tick)
    assert _starts(mid, DRUM_CH)[:7] == pytest.approx([0, 0.2, 0.4, 0.6, 0.8, 1, 1 + 2 / 3], abs=tick)
