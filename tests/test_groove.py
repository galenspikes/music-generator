"""groove: one chart and one drum loop, written as a piece of one section and
rendered by the arrangement module, like any song."""

import io
import random

import mido
import pytest

from musicgen import arrangement as A
from musicgen.events import BlockChord, DrumHits, Note, Rest
from musicgen.groove import groove_spec
from musicgen.instruments import resolve_instrument
from musicgen.params import apply_arg_normalization, build_parser
from musicgen.web import generator_api as api


def args(**over):
    ns = build_parser().parse_args([])
    vars(ns).update({"keys": "C::maj7, A::min9, D::min7, G::13", "seconds": 8, **over})
    apply_arg_normalization(ns)
    return ns


def events(seed=1, **over):
    rng = random.Random(seed)
    return A.build_events(groove_spec(args(**over), rng), rng)


def chords(evs):
    """The pitch classes of each chord struck, in time order."""
    return [frozenset(n % 12 for n in e.notes) for e in evs if isinstance(e, BlockChord)]


def drum_hits(evs):
    return [(e.when, e.dur, tuple(h.note for h in e.hits)) for e in evs if isinstance(e, DrumHits)]


# --- how long it plays ------------------------------------------------------------

def test_it_plays_for_its_seconds_cycling_the_chart():
    evs, total = events(chord_len="q")
    assert total == 16.0
    assert [min(e.notes) % 12 for e in evs if isinstance(e, BlockChord)] == [0, 9, 2, 7] * 4


@pytest.mark.parametrize("seconds", [1, 60])
def test_the_full_progression_plays_once_and_stops(seconds):
    evs, total = events(chord_len="q", full_progression=True, seconds=seconds, perc_main="qb")
    assert total == 4.0
    assert (len(chords(evs)), len(drum_hits(evs))) == (4, 4)


def test_one_pass_of_bare_roots_is_one_chord_each():
    assert events(keys="C, Am, F", chord_len="h", full_progression=True)[1] == 6.0
    assert events(random_roots=True, chord_len="q", full_progression=True)[1] == 12.0


def test_the_result_says_how_long_one_pass_is():
    r = api.generate({"keys": "C::maj7, F::maj7", "chord_len": "w", "bpm": 120,
                      "seconds": 60, "full_progression": True})
    assert (r.duration_seconds, r.mode) == (4.0, "full-progression")


def test_a_pass_longer_than_the_limit_is_cut_there():
    spec = groove_spec(args(keys="C::maj7*1500", chord_len="w", bpm=60, full_progression=True))
    assert A.build_events(spec)[1] == 5400.0
    assert spec.warnings == ["seconds: 6000 is above the maximum, using 5400."]


# --- what it plays ------------------------------------------------------------------

def test_bare_roots_choose_a_family_on_every_pass():
    played = chords(events(keys="C, Am, F", chords=["triads", "sevenths", "quartal"],
                           chord_len="q", seconds=30)[0])
    assert len({tuple(played[i:i + 3]) for i in range(0, len(played), 3)}) > 3


@pytest.mark.parametrize("family, minor_chords", [
    ("triads", {frozenset({9, 0, 4})}),                                   # A minor
    ("sevenths", {frozenset({9, 0, 4, 7}), frozenset({9, 0, 4, 8})}),     # Am7, Am(maj7)
])
def test_a_bare_minor_root_draws_the_family_s_minor_chords(family, minor_chords):
    played = chords(events(keys="Am", chords=[family], chord_len="q", seconds=8)[0])
    assert played and set(played) <= minor_chords


def test_a_bare_root_without_m_draws_the_major_ones():
    assert set(chords(events(keys="A", chords=["triads"], chord_len="q", seconds=2)[0])) == {
        frozenset({9, 1, 4})}


def test_drum_hits_last_as_long_as_they_are_written():
    assert drum_hits(events(perc_main="qb, ec, er", seconds=1)[0]) == [
        (0.0, 1.0, (36,)), (1.0, 0.5, (38,))]


@pytest.mark.parametrize("more", [
    {}, {"perc_main_key": "funk:4/4:med"}, {"perc_stages": ["4:qc|qb"]},
    {"perc_ghost_rate": 1.0}])
def test_no_perc_silences_every_way_of_asking_for_drums(more):
    evs, total = events(perc_main="qb", no_perc=True, **more)
    assert not drum_hits(evs)
    assert [e for e in evs if isinstance(e, Rest)] == [Rest(0.0, total, "drums")]


def test_merged_voices_share_one_track_and_its_instrument():
    ns = args(split_stems=False, instrument="organ", voice_instrument=["bass=slapbass"])
    midi = A.build_midi(groove_spec(ns))
    programs = [(m.channel, m.program) for t in midi.mid.tracks for m in t
                if m.type == "program_change" and m.channel != 9]
    assert programs == [(0, resolve_instrument("organ"))]


def test_a_voice_has_its_own_instrument():
    r = api.generate({"seconds": 2, "instrument": "piano", "voice_instrument": ["Bass=slapbass"]})
    assert {t.name: t.program for t in r.tracks if t.name != "drums"} == {
        **dict.fromkeys(("soprano", "alto", "tenor"), resolve_instrument("piano")),
        "bass": resolve_instrument("slapbass")}


def test_dense_voicing_is_one_melodic_track():
    midi = A.build_midi(groove_spec(args(voicing="dense")))
    assert len([t for t in midi.mid.tracks if any(m.type == "note_on" for m in t)]) == 1


# --- the same as a song -------------------------------------------------------------

@pytest.mark.parametrize("satb", ["static", "block", "arpeggio", "counterpoint"])
def test_a_groove_and_a_one_section_song_play_the_same_notes(satb):
    """Nothing tells them apart, if no chord is left to choose."""
    groove, length = events(chords_order="roundrobin", chord_len="q", satb_style=satb, bass_style="walking",
                            counterpoint_suspension_prob=0.0, counterpoint_anticipation_prob=0.0,
                            perc_main="qb, er, ec")
    song = A.build_spec({
        "tempo": 120,
        "defaults": {"chord_length": "q", "satb": satb, "bass": {"style": "walking"},
                     "counterpoint": {"suspension_prob": 0.0, "anticipation_prob": 0.0},
                     "perc": {"main": "qb, er, ec"}},
        "sections": [{"name": "a", "keys": "C::maj7, A::min9, D::min7, G::13", "beats": 16}]})
    played, song_length = A.build_events(song, random.Random(1))

    def notes(evs):
        out = []
        for e in evs:
            if isinstance(e, BlockChord):
                out += [(e.when, e.dur, n) for n in e.notes]
            elif isinstance(e, Note):
                out.append((e.when, e.dur, e.pitch))
        return sorted(out)
    assert length == song_length == 16.0
    assert notes(groove) == notes(played)
    assert drum_hits(groove) == drum_hits(played)


# --- the lead -------------------------------------------------------------------------

def lead_notes(evs):
    return [(e.when, e.dur, e.pitch) for e in evs if isinstance(e, Note) and e.voice == "lead"]


def test_the_lead_is_off_and_its_settings_then_change_nothing():
    """Off, a groove has no lead and draws nothing for one: the rest of the take is the
    same note for note, whatever the lead's other settings say."""
    plain = A.build_midi(groove_spec(args(perc_main="qb, qc"), random.Random(3)), random.Random(3)).to_bytes()
    unlit = A.build_midi(groove_spec(args(perc_main="qb, qc", lead_instrument="flute", lead_density=0.9,
                                          lead_motif="q1 q2 q3 q4", lead_register="low"),
                                     random.Random(3)), random.Random(3)).to_bytes()
    assert plain == unlit
    assert "lead" not in groove_spec(args()).sections[0]


def test_a_groove_with_the_lead_on_plays_one_on_its_own_track():
    r = api.generate({"seconds": 8, "lead": True, "lead_instrument": "flute"})
    assert {t.name: t.program for t in r.tracks}["lead"] == resolve_instrument("flute")
    assert [t.notes for t in r.tracks if t.name == "lead"][0] > 0


def test_a_written_motif_is_what_the_lead_states_first():
    played, _ = events(lead=True, lead_motif="q1 q2 q3 q4", lead_register="mid")
    first_bar = [note for note in lead_notes(played) if note[0] < 4.0]
    assert [(when, dur) for when, dur, _ in first_bar] == [(0.0, 1.0), (1.0, 1.0), (2.0, 1.0), (3.0, 1.0)]


def test_a_groove_and_a_one_section_song_play_the_same_lead():
    groove, _ = events(lead=True, lead_motif="q1 e2 e3 h5", lead_rests=0.0, lead_register="mid")
    song = A.build_spec({
        "tempo": 120,
        "sections": [{"name": "a", "keys": "C::maj7, A::min9, D::min7, G::13", "beats": 16,
                      "lead": {"motif": "q1 e2 e3 h5", "rests": 0.0, "register": "mid"}}]})
    played, _ = A.build_events(song, random.Random(1))
    assert lead_notes(groove) == lead_notes(played) != []


def test_the_lead_needs_separate_tracks_and_says_what_it_waits_for():
    from musicgen.settings import idle_reasons
    assert idle_reasons(args(lead=True, split_stems=False))["lead"] == "does nothing while separate tracks is off"
    assert idle_reasons(args())["lead_motif"] == "does nothing while the lead is off"
    assert idle_reasons(args(lead=True, lead_motif="q1 q2"))["lead_density"] == (
        "does nothing while the motif is written out")


# --- in memory -------------------------------------------------------------------------

def test_it_renders_to_bytes_and_a_seed_repeats():
    def render():
        rng = random.Random(7)
        ns = args(chords=["triads", "sevenths"], keys="C, Am", perc_main="qb, qc",
                  perc_interrupters=["sc,sc"], perc_fill_rate=0.5, velocity_mode_chords="human")
        return A.build_midi(groove_spec(ns, rng), rng).to_bytes()
    data = render()
    assert data == render()
    assert any(m.type == "note_on" for m in mido.MidiFile(file=io.BytesIO(data)))
