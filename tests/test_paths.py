"""Paths: a section's setting written "start:end" moves in a straight line from its
first beat to its last (docs/reference/song-format.md, "Paths")."""

import copy
import random

import mido
import pytest

from musicgen import arrangement as A
from musicgen.errors import InvalidSongError
from musicgen.notes import DRUM_CH, LEAD_CH
from musicgen.percussion.drum_map import load_drum_map_from
from musicgen.ramp import Ramp, Scaled, at, ends, is_path
from musicgen.song_schema import check_song

TPB = 480


def take(raw: dict, seed: int = 7, touch: str = "uniform", **options) -> mido.MidiFile:
    spec = A.build_spec(copy.deepcopy(raw), touch, touch, **options)
    return A.build_midi(spec, rng=random.Random(seed), drum_map=load_drum_map_from(None)).mid


def events(mid: mido.MidiFile, kind: str):
    """(beat, track index, message) of every message of ``kind``."""
    out = []
    for i, track in enumerate(mid.tracks):
        now = 0
        for msg in track:
            now += msg.time
            if msg.type == kind and (kind != "note_on" or msg.velocity):
                out.append((now / TPB, i, msg))
    return out


def struck(mid: mido.MidiFile, channels=range(16)) -> list[tuple[float, int, int]]:
    """(beat, pitch, velocity) of each note struck on ``channels``, in time order."""
    return sorted((when, msg.note, msg.velocity) for when, _, msg in events(mid, "note_on")
                  if msg.channel in channels)


def onsets(mid: mido.MidiFile, channels=range(4)) -> list[float]:
    return sorted({round(when, 6) for when, _, _ in struck(mid, channels)})


def song(*sections, **top) -> dict:
    return {"title": "t", "tempo": 120, "sections": list(sections), **top}


def section(name="a", **settings) -> dict:
    return {"name": name, "keys": "C::maj7, F::maj7, G::7, C::maj7", "beats": 16, **settings}


# --- the ramp itself --------------------------------------------------------------------

def test_a_ramp_runs_straight_from_start_to_end_and_holds_outside_them():
    ramp = Ramp(72.0, 92.0, 16.0)
    assert [ramp.at(b) for b in (-4, 0, 4, 8, 16, 40)] == [72, 72, 77, 82, 92, 92]
    assert Ramp(1.0, 3.0, 0.0).at(5) == 1.0
    assert at(0.4, 99) == 0.4


def test_scaled_multiplies_and_stays_between_its_limits():
    assert Scaled(0.5, Ramp(0.0, 4.0, 4.0)).at(1) == 0.5
    assert Scaled(0.5, Ramp(0.0, 4.0, 4.0)).at(4) == 1.0


def test_a_path_is_text_with_one_colon():
    assert is_path("72:92") and is_path(" e : w ")
    assert not is_path(72) and not is_path("C::maj7") and not is_path("72")
    assert ends(" e : w ") == ("e", "w")


# --- what the song format takes -------------------------------------------------------

def test_every_setting_that_moves_takes_a_path():
    raw = song(section(
        tempo="72:92", swing="0:0.3", chord_length="e:w", chord_fill_rate="0:1",
        dynamics={"intensity": "0.5:1.2"},
        mix={"soprano": {"vol": "40:100", "pan": "0:127", "reverb": "0:90", "chorus": "10:0"},
             "drums": {"vol": "100:60"}},
        perc={"main": "eb,eg", "fill_rate": "0:0.5", "ghost_rate": "0:0.8"},
        lead={"density": "0.2:0.9", "rests": "0:0.5"},
        counterpoint={"step": "1:0.25", "suspension_prob": "0:1", "anticipation_prob": "1:0"},
        bass={"style": "walking", "step": "1:0.25"}))
    checked, warnings = check_song(copy.deepcopy(raw))
    assert warnings == []
    assert checked["sections"][0]["tempo"] == "72:92"
    take(raw)  # and it plays


def test_each_end_is_checked_like_the_number_it_stands_for():
    _, warnings = check_song(song(section(tempo="72:2000")))
    assert any("end of the path" in w for w in warnings)
    with pytest.raises(InvalidSongError, match="start of the path"):
        check_song(song(section(tempo="fast:92")))


@pytest.mark.parametrize("value", ["1:2:3", ":92", "72:"])
def test_a_path_has_exactly_two_ends(value):
    with pytest.raises(InvalidSongError, match="a path is two values"):
        check_song(song(section(tempo=value)))


def test_a_setting_that_cannot_move_says_which_can():
    with pytest.raises(InvalidSongError, match=r"beats can't move\. A path .* works on tempo"):
        check_song(song(section(beats="8:16")))


def test_defaults_hold_one_value():
    with pytest.raises(InvalidSongError, match="defaults hold one value"):
        check_song(song(section(), defaults={"tempo": "72:92"}))
    with pytest.raises(InvalidSongError, match="defaults hold one value"):
        check_song(song(section(), defaults={"mix": {"bass": {"vol": "0:100"}}}))


def test_a_moving_chord_length_needs_the_section_to_say_how_long_it_lasts():
    with pytest.raises(InvalidSongError, match="chord_length moves, so the section needs beats"):
        A.build_spec(song({"name": "a", "keys": "C::maj7", "chord_length": "e:w"}))


def test_chord_length_takes_a_number_of_beats():
    plain = take(song(section(chord_length="h")))
    assert onsets(take(song(section(chord_length=2)))) == onsets(plain)


# --- a path whose ends are the same plays as the number --------------------------------

@pytest.mark.parametrize("settings", [
    {"dynamics": {"intensity": 0.8}},
    {"swing": 0.3},
    {"chord_fill_rate": 0.5, "chord_length": "q"},
    {"perc": {"main": "eb,eg", "interrupters": ["sb,sb,sb,sb"], "fill_rate": 0.4}},
    {"perc": {"main": "eb,er,eg,er", "ghost_rate": 0.5}},
    {"lead": {"density": 0.6, "rests": 0.3}},
    {"satb": "counterpoint", "counterpoint": {"step": 0.4, "suspension_prob": 0.5,
                                              "anticipation_prob": 0.3}},
    {"satb": "arpeggio", "counterpoint": {"step": 0.25}},
    {"bass": {"style": "walking", "step": 0.5}},
], ids=lambda s: ",".join(s))
def test_a_path_that_stays_put_plays_what_its_number_plays(settings):
    def as_path(value):
        if isinstance(value, dict):
            return {k: as_path(v) if k not in ("main", "interrupters", "style") else v
                    for k, v in value.items()}
        return f"{value}:{value}" if isinstance(value, float) else value

    moving = {k: as_path(v) if k not in ("satb", "chord_length") else v
              for k, v in settings.items()}
    assert struck(take(song(section(**moving)))) == struck(take(song(section(**settings))))


# --- each setting moves ----------------------------------------------------------------

def test_tempo_moves_through_the_section_in_quarter_beats():
    mid = take(song(section(tempo="72:92"), section("b", tempo=92)))
    tempos = [(when, mido.tempo2bpm(msg.tempo)) for when, _, msg in events(mid, "set_tempo")
              if when > 0 or msg.tempo != mido.bpm2tempo(120)]
    assert tempos[0] == (0.0, pytest.approx(72))
    assert tempos[1] == (0.25, pytest.approx(72 + 20 * 0.25 / 16))
    assert tempos[32] == (8.0, pytest.approx(82))
    assert all(later > earlier for (_, earlier), (_, later) in zip(tempos[:64], tempos[1:64]))
    assert tempos[-1] == (16.0, pytest.approx(92))
    assert len(tempos) == 65


def test_a_moving_tempo_lasts_as_long_as_its_tempo_map_plays():
    raw = song(section(tempo="60:120"))
    expected = sum(0.25 * 60 / (60 + 60 * k * 0.25 / 16) for k in range(64))
    assert A._seconds(A.build_spec(copy.deepcopy(raw)).sections) == pytest.approx(expected)
    # A section of its own first: the opening tempo is the queue's "first section's
    # tempo" bug, not this one's.
    opened = song(section("in", beats=4), section(tempo="60:120"))
    assert take(opened).length == pytest.approx(2 + expected, abs=0.01)


def test_a_section_cut_short_keeps_the_path_it_was_written_with():
    """``length`` cuts the song; the cut section's path still runs across its written
    length, so it stops partway rather than squeezing the whole path in."""
    mid = take(song(section(tempo="60:120"), length={"seconds": 8}))
    bpms = [mido.tempo2bpm(msg.tempo) for when, _, msg in events(mid, "set_tempo") if when > 0]
    assert 20 < len(bpms) < 64
    assert bpms == pytest.approx([60 + 60 * k * 0.25 / 16 for k in range(1, len(bpms) + 1)])


def test_the_command_lines_tempo_scales_both_ends_of_a_path():
    raw = song(section(tempo="60:90"), tempo=120)
    assert A.with_overrides(raw, {"tempo": 60})["sections"][0]["tempo"] == "30:45"


def test_intensity_makes_notes_louder_as_it_rises():
    velocities = [v for _, _, v in struck(take(song(section(dynamics={"intensity": "0.4:1.4"}))),
                                          range(4))]
    quarter = len(velocities) // 4
    assert sum(velocities[-quarter:]) > 1.5 * sum(velocities[:quarter])


def test_a_moving_send_changes_under_a_held_note():
    mid = take(song(section(chord_length="w", satb="block",
                            mix={"soprano": {"vol": "40:100", "reverb": "90:0"}})))
    played = {i for _, i, _ in events(mid, "note_on")}
    moving = [(when, i, msg) for when, i, msg in events(mid, "control_change")
              if msg.control in (7, 91) and i not in played and msg.channel == 0]
    vol = [(when, msg.value) for when, _, msg in moving if msg.control == 7]
    reverb = [(when, msg.value) for when, _, msg in moving if msg.control == 91]
    assert len({i for _, i, _ in moving}) == 1  # a track of its own
    assert vol[0] == (0.0, 40) and vol[-1][1] == 100 and len(vol) == 61
    assert [v for _, v in vol] == list(range(40, 101))
    assert reverb[0] == (0.0, 90) and reverb[-1][1] == 0
    assert all(0 < when < 4 for when, v in vol[1:7])  # under the first chord, held 4 beats
    assert vol[30][0] == pytest.approx(16 * (69.5 - 40) / 60)


def test_a_moving_drum_send_goes_to_the_drums_channel():
    mid = take(song(section(perc={"main": "eb,eg"}, mix={"drums": {"vol": "100:60"}})))
    values = [msg.value for _, _, msg in events(mid, "control_change")
              if msg.channel == DRUM_CH and msg.control == 7]
    assert values[-41:] == list(range(100, 59, -1))


def test_swing_moves_through_the_section():
    spec = A.build_spec(song(section(swing="0:0.4"), section("b", swing=0.2)))
    swing = A.swing_lookup(spec)
    assert [swing(b) for b in (0, 8, 15.999)] == pytest.approx([0, 0.2, 0.4], abs=1e-3)
    assert swing(16) == 0.2


def first_and_last_half(times: list[float], beats: float = 16) -> tuple[int, int]:
    return (sum(1 for t in times if t < beats / 2), sum(1 for t in times if t >= beats / 2))


def test_ghost_notes_come_in_as_the_ghost_rate_rises():
    mid = take(song(section(beats=32, perc={"main": "eb,er,eg,er", "ghost_rate": "0:0.9"})))
    plain = take(song(section(beats=32, perc={"main": "eb,er,eg,er"})))
    extra = len(struck(mid, [DRUM_CH])) - len(struck(plain, [DRUM_CH]))
    early, late = first_and_last_half([w for w, *_ in struck(mid, [DRUM_CH])], 32)
    plain_early, plain_late = first_and_last_half([w for w, *_ in struck(plain, [DRUM_CH])], 32)
    assert extra > 0
    assert late - plain_late > 2 * (early - plain_early)


def test_fills_come_in_as_the_fill_rate_rises():
    perc = {"main": "qb,qg", "interrupters": ["ss,ss,ss,ss"]}
    mid = take(song(section(beats=64, perc={**perc, "fill_rate": "0:1"})))
    snares = [w for w, note, _ in struck(mid, [DRUM_CH]) if w % 1]
    early, late = first_and_last_half(snares, 64)
    assert early < late


def test_the_lead_rests_more_as_its_rests_rise():
    mid = take(song(section(beats=64, lead={"density": 0.8, "rests": "0:1"})))
    early, late = first_and_last_half(onsets(mid, [LEAD_CH]), 64)
    assert late < early


def test_a_rising_density_gives_the_lead_more_notes():
    mid = take(song(section(beats=64, lead={"density": "0.1:1"})))
    early, late = first_and_last_half(onsets(mid, [LEAD_CH]), 64)
    assert late > early


def gaps(times: list[float]) -> list[float]:
    return [b - a for a, b in zip(times, times[1:])]


def test_chords_lengthen_along_a_chord_length_path():
    mid = take(song(section(satb="block", chord_length="e:w")))
    times = onsets(mid)
    assert times[:3] == pytest.approx([0, 0.5, 0.5 + (0.5 + 3.5 * 0.5 / 16)], abs=1 / TPB)
    assert all(b > a for a, b in zip(gaps(times), gaps(times)[1:]))
    assert onsets(take(song(section(satb="block", chord_length="0.5:4")))) == times


def test_a_path_starts_at_its_own_sections_first_beat():
    moving = section("m", satb="arpeggio", counterpoint={"step": "0.25:2"})
    plain = section("p", satb="block")
    first = onsets(take(song(moving, plain)))
    second = onsets(take(song(plain, moving)))
    assert [t for t in first if t < 16] == pytest.approx([t - 16 for t in second if t >= 16])


def test_an_arpeggio_slows_along_its_step():
    times = onsets(take(song(section(satb="arpeggio", bass={"style": "none"},
                                     counterpoint={"step": "0.25:1"}))), range(3))
    early, late = first_and_last_half(times)
    assert early > late


def test_a_walking_bass_slows_along_its_step():
    mid = take(song(section(satb="block", bass={"style": "walking", "step": "0.25:2"})))
    times = onsets(mid, [3])
    assert times[:2] == [0, 0.25]
    early, late = first_and_last_half(times)
    assert early > 1.5 * late


def test_counterpoint_moves_slower_as_its_step_rises():
    fast = onsets(take(song(section(satb="counterpoint", counterpoint={"step": 0.25}))))
    slowing = onsets(take(song(section(satb="counterpoint", counterpoint={"step": "0.25:2"}))))
    assert len(slowing) < len(fast)


def test_a_block_or_a_form_entry_can_move():
    raw = {"title": "t", "tempo": 120,
           "blocks": {"a": section(tempo="60:90")},
           "form": [{"a": None}, {"a": {"tempo": "90:60"}}]}
    bpms = [mido.tempo2bpm(msg.tempo) for when, _, msg in events(take(raw), "set_tempo")
            if when > 0]
    assert bpms[0] == pytest.approx(60 + 30 * 0.25 / 16)
    assert max(bpms) == pytest.approx(90)
    assert bpms[-1] == pytest.approx(60 + 30 * 0.25 / 16)


def test_defaults_take_a_chord_length_as_a_letter_as_the_rack_does():
    """The instrument reads a song's defaults into the rack, whose chord length is a
    letter: a number there would stop the song opening."""
    with pytest.raises(InvalidSongError, match=r"defaults.chord_length: 2 isn't one of w, h"):
        check_song(song(section(), defaults={"chord_length": 2}))


def test_a_chord_length_that_is_neither_says_what_it_could_be():
    with pytest.raises(InvalidSongError, match=r"'hh' isn't one of w, h, q, e, s, t, or a number "
                                               r"of beats\. Did you mean 'h'\?"):
        check_song(song(section(chord_length="hh")))
