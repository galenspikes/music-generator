"""Tests for the arrangement layer (song spec -> events -> MIDI)."""

import random

import pytest

from musicgen.events import (
    BlockChord, Control, DrumHits, Note, Program, Tempo, render_events)
from musicgen.midiout import MidiOut
from musicgen.notes import DUR_MAP
from musicgen.instruments import resolve_instrument
from musicgen.percussion.drum_map import get_drum_map
from musicgen.chord_tokens import key_roots
from musicgen import arrangement as A
from musicgen import lanes
from musicgen.ramp import at
from musicgen.settings import MAX_SECONDS
from musicgen.song_schema import check_song


RAW = {
    "title": "t",
    "tempo": 120,
    "defaults": {"instrument": "epiano", "chord_length": "q",
                 "bass": {"style": "root"}},
    "sections": [
        {"name": "a", "repeat": 2, "keys": "C::maj, F::maj"},
        {"name": "b", "beats": 16, "tempo": 90, "instrument": "saw",
         "keys": "G::maj", "voices": {"soprano": "strings"}},
    ],
}


def test_build_spec_merges_defaults():
    spec = A.build_spec(RAW)
    a, b = spec.sections
    assert a["instrument"] == "epiano"          # inherited default
    assert a["chord_length"] == "q"
    assert b["instrument"] == "saw"             # overridden
    assert b["tempo"] == 90                     # section tempo
    assert a["tempo"] == 120                    # falls back to global


def test_build_spec_errors():
    with pytest.raises(ValueError):
        A.build_spec({"sections": []})
    with pytest.raises(ValueError):
        A.build_spec({"sections": [{"name": "x"}]})        # missing keys
    with pytest.raises(ValueError):
        A.build_spec({"sections": [{"keys": "C", "chord_length": "Z"}]})


def test_section_beats_repeat_and_beats():
    # repeat: 2 passes of a 2-chord chart at quarter notes = 2 * (2*1.0) = 4
    assert A._section_beats({"repeat": 2}, seq_len=2, chord_len=1.0) == 4.0
    # beats: 16, whatever the chart's length
    assert A._section_beats({"beats": 16}, seq_len=2, chord_len=1.0) == 16.0


def test_build_events_timeline():
    spec = A.build_spec(RAW)
    events, total = A.build_events(spec)
    # section a: repeat 2 * (2 chords * 1 beat) = 4 beats; section b: 16 beats
    assert total == pytest.approx(20.0)

    # one tempo event per section, at the section start
    tempos = [(e.when, e.bpm) for e in events if isinstance(e, Tempo)]
    assert tempos == [(0.0, 120), (4.0, 90)]

    # program events: 4 voices per section, all at section starts
    progs = [(e.when, (e.voice, e.program)) for e in events if isinstance(e, Program)]
    assert len(progs) == 8
    assert all(w in (0.0, 4.0) for w, _ in progs)

    # section b soprano should be 'strings', bass channel default epiano-era
    saw = resolve_instrument("strings")
    assert (4.0, ("soprano", saw)) in progs

    # events are time-sorted with tempo/program before notes at the same beat
    whens = [e.when for e in events]
    assert whens == sorted(whens)


def test_render_with_stems_writes_stem_files(tmp_path):
    spec = A.build_spec(RAW)
    out = str(tmp_path / "song.mid")
    A.render(spec, out, stems=True)
    for name in ("soprano", "alto", "tenor", "bass"):
        assert (tmp_path / f"song_{name}.mid").exists()
    assert not (tmp_path / "song_drums.mid").exists()  # it has no drums


def test_render_produces_valid_midi_with_tempo_map(tmp_path):
    spec = A.build_spec(RAW)
    out = str(tmp_path / "song.mid")
    A.render(spec, out)
    import mido
    mid = mido.MidiFile(out)
    tempos = [m for tr in mid.tracks for m in tr if m.type == "set_tempo"]
    # at least the two section tempos appear in the map
    assert len(tempos) >= 2
    assert mid.length > 0


@pytest.mark.parametrize("stems", [False, True])
def test_a_first_section_plays_at_its_own_tempo(tmp_path, stems):
    """Only the conductor track holds tempos: a song tempo written on every track
    after it would win at beat 0 and play the first section at the song's."""
    import mido
    spec = A.build_spec({"tempo": 120, "sections": [
        {"keys": "C::maj7", "tempo": 60, "beats": 16, "chord_length": "q"}]})
    out = tmp_path / "song.mid"
    A.render(spec, str(out), stems=stems)
    files = sorted(tmp_path.glob("song_*.mid")) if stems else [out]
    assert files
    for path in files:
        assert mido.MidiFile(path).length == pytest.approx(16.0), path.name


# --- Thread 1a: form references (blocks + form) --------------------------

FORM_RAW = {
    "title": "form-song",
    "tempo": 120,
    "defaults": {"chord_length": "q"},
    "blocks": {
        "verse": {"keys": "C::maj, F::maj", "bass": {"style": "root"}},
        "chorus": {"keys": "G::maj, C::maj", "bass": {"style": "octaves"}},
    },
    "form": ["verse", "chorus", "verse", {"chorus": {"tempo": 130}}],
}


def test_expand_form_names_and_overrides():
    spec = A.build_spec(FORM_RAW)
    names = [s["name"] for s in spec.sections]
    assert names == ["verse", "chorus", "verse-2", "chorus-2"]
    assert spec.sections[0]["bass"]["style"] == "root"
    assert spec.sections[1]["bass"]["style"] == "octaves"
    # inline per-occurrence override applies only to that one instance
    assert spec.sections[3]["tempo"] == 130
    assert spec.sections[1]["tempo"] == 120


def test_a_form_is_written_out_as_the_sections_it_plays():
    song = {**FORM_RAW, "title": "Form", "length": {"seconds": 90},
            "sections": [{"name": "left out", "keys": "D::min"}]}
    written = A.form_as_sections(song)
    assert "blocks" not in written and "form" not in written
    assert [s["name"] for s in written["sections"]] == ["verse", "chorus", "verse-2", "chorus-2"]
    assert written["sections"][3]["tempo"] == 130 and "tempo" not in written["sections"][1]
    # only the form changes: the rest stays, and a target length still loops at render time
    assert {k: v for k, v in written.items() if k != "sections"} == {
        k: v for k, v in song.items() if k not in ("sections", "blocks", "form")}
    assert A.build_spec(written).sections == A.build_spec(song).sections
    assert song["form"] and FORM_RAW["blocks"]["verse"] == {"keys": "C::maj, F::maj", "bass": {"style": "root"}}


def test_a_song_without_a_form_is_left_as_it_is():
    song = {"sections": [{"name": "A", "keys": "C"}]}
    assert A.form_as_sections(song) is song


# --- the rack's changes, written into a song --------------------------------------

def _drums_and_notes(spec):
    events, beats = A.build_events(spec, rng=random.Random(7))
    return beats, [(type(e).__name__, getattr(e, "when", None), repr(e)) for e in events]


@pytest.mark.parametrize("overrides", [
    {"tempo": 150},
    {"swing": 0.3, "bass": {"style": "walking"}},
    {"voices": {"bass": "organ"}, "mix": {"drums": {"vol": 90}}},
    {"perc": {"main": "qb,eg,qc,eg", "fill_rate": 0.2, "interrupters": ["sc,sc,sc,sc"]}},
])
def test_a_song_with_the_racks_changes_written_in_plays_as_with_them_laid_over(overrides):
    song = {**FORM_RAW, "title": "Form", "tempo": 100,
            "defaults": {"voices": {"alto": "sax"}, "perc": {"main_key": "funk:4/4:med"}}}
    written = A.with_overrides(song, overrides)
    assert _drums_and_notes(A.build_spec(written)) == _drums_and_notes(A.build_spec(song, overrides=overrides))
    assert check_song(written)[1] == []  # a song file as good as any


def test_writing_in_a_tempo_scales_the_sections_own():
    song = {"tempo": 100, "sections": [{"name": "a", "keys": "C"}, {"name": "b", "keys": "F", "tempo": 130}]}
    written = A.with_overrides(song, {"tempo": 150})
    assert written["tempo"] == 150 and "tempo" not in written.get("defaults", {})
    assert [s.get("tempo") for s in written["sections"]] == [None, 195]
    assert song["sections"][1]["tempo"] == 130  # the caller's song isn't touched


def test_voices_and_mix_are_written_in_whole():
    song = {"defaults": {"voices": {"alto": "sax", "bass": "organ"}, "mix": {"bass": {"vol": 80}}},
            "sections": [{"name": "a", "keys": "C"}]}
    written = A.with_overrides(song, {"voices": {"bass": "piano"}, "mix": {"drums": {"pan": 20}}})
    assert written["defaults"]["voices"] == {"bass": "piano"}
    assert written["defaults"]["mix"] == {"drums": {"pan": 20}}


def test_no_changes_leave_the_song_as_it_is():
    song = {"sections": [{"name": "A", "keys": "C"}]}
    assert A.with_overrides(song, {}) is song and A.with_overrides(song, None) is song


def test_expand_form_unknown_block_errors():
    bad = {"blocks": {"verse": {"keys": "C"}}, "form": ["chorus"]}
    with pytest.raises(ValueError):
        A.build_spec(bad)


def test_expand_form_requires_blocks():
    with pytest.raises(ValueError):
        A.build_spec({"form": ["verse"]})


def test_expand_form_bad_entry_errors():
    bad = {"blocks": {"verse": {"keys": "C"}},
           "form": [{"verse": {}, "chorus": {}}]}  # not a single-key mapping
    with pytest.raises(ValueError):
        A.build_spec(bad)


# --- Thread 1b: cross-section voice-leading continuity --------------------

def test_build_chord_timeline_prev_sop_seeds_first_voicing():
    from musicgen.notes import ChordDef
    from musicgen import composition as C
    from musicgen.voicing import realize_SATB

    chord = ChordDef(root_pc=0, pcs=(0, 4, 7))
    tl_seeded = C.build_chord_timeline([chord], beats_total=1.0,
                                       base_len_beats=1.0,
                                       prev_sop=72, bass_anchor=50)
    expected = realize_SATB(72, chord.root_pc, list(chord.pcs),
                            bass_pc=chord.bass_pc, bass_anchor=50)
    assert tl_seeded[0][2] == expected


def test_build_events_threads_prev_sop_between_sections(monkeypatch):
    calls = []
    orig = lanes.voice_chords

    def spy(*args, **kwargs):
        calls.append(kwargs.get("prev_sop"))
        return orig(*args, **kwargs)

    monkeypatch.setattr(lanes, "voice_chords", spy)
    spec = A.build_spec(RAW)
    A.build_events(spec)
    assert len(calls) == 2
    assert calls[0] is None       # first section starts with no lead-in
    assert calls[1] is not None   # second section is seeded from the first


# --- Thread 1c: transitions / fills at section boundaries -----------------

def test_parse_transition_fill_units():
    assert A._parse_transition_fill("1beat") == 1.0
    assert A._parse_transition_fill("8beats") == 8.0
    assert A._parse_transition_fill("2.5 beats") == 2.5
    assert A._parse_transition_fill(6) == 6.0


def test_a_fill_with_no_fill_patterns_says_it_does_nothing():
    # Without fill patterns, a fill rate or a transition's fill plays the main pattern
    # again: the same notes. It says so, once for each setting, naming the sections.
    def song(perc, **section):
        return {"title": "t", "tempo": 120,
                "defaults": {"chord_length": "q", "perc": {"main": "qk,qh,qs,qh", **perc}},
                "sections": [{"name": "a", "beats": 8, "keys": "C::maj", **section},
                             {"name": "b", "beats": 8, "keys": "G::maj"}]}

    def notes(raw):
        events, _ = A.build_events(A.build_spec(raw), rng=random.Random(1))
        return [(e.when, [h.note for h in e.hits]) for e in events if isinstance(e, DrumHits)]

    asked = song({"fill_rate": 0.8}, transition={"fill": 4})
    assert notes(asked) == notes(song({}))
    assert A.build_spec(asked).warnings == [
        "perc.fill_rate does nothing without fill patterns to play (perc.interrupters), "
        "in sections a, b.",
        "transition.fill does nothing without fill patterns to play (perc.interrupters), "
        "in section a."]
    with_fills = song({"fill_rate": 0.8, "interrupters": ["ss,ss,ss,ss,qk,qk"]}, transition={"fill": 4})
    assert A.build_spec(with_fills).warnings == []
    assert notes(with_fills) != notes(song({}))


def _two_sections(a: dict, defaults: dict | None = None) -> dict:
    return {"defaults": defaults or {},
            "sections": [{"name": "a", "keys": "C::maj7", "beats": 4, **a},
                         {"name": "b", "keys": "F::maj7", "beats": 4}]}


@pytest.mark.parametrize("a, warning", [
    ({"chord_interrupters": ["ec,er"]},
     "chord_interrupters does nothing while chord_fill_rate is 0, in section a."),
    ({"chord_fill_rate": 0.5},
     "chord_fill_rate does nothing without chord rhythms to play (chord_interrupters), "
     "in section a."),
    ({"bass": {"lock_kick": True}, "perc": {"main": "qb,eg,qc,eg"}},
     "bass.lock_kick does nothing while bass.style is follow, in section a."),
    ({"bass": {"style": "root", "lock_kick": True}},
     "bass.lock_kick does nothing without drums (perc.main), in section a."),
    ({"bass": {"step": 0.25}}, "bass.step does nothing while bass.style is follow, in section a."),
    ({"bass": {"style": "root", "step": 0.25, "lock_kick": True}, "perc": {"main": "qb,qc"}},
     "bass.step does nothing while bass.lock_kick is on, in section a."),
    ({"voicing": "dense", "bass": {"style": "walking"}},
     "bass.style does nothing while the voicing is dense, in section a."),
    ({"voicing": "dense", "satb": "counterpoint"},
     "satb does nothing while the voicing is dense, in section a."),
    ({"repeat": 3}, "repeat does nothing while beats is set, in section a."),
])
def test_a_section_setting_that_does_nothing_says_so(a, warning):
    assert A.build_spec(_two_sections(a)).warnings == [warning]


def test_a_default_that_does_nothing_anywhere_says_so_naming_the_sections():
    song = _two_sections({}, defaults={"voicing": "dense", "satb": "arpeggio"})
    assert A.build_spec(song).warnings == [
        "satb does nothing while the voicing is dense, in sections a, b."]


@pytest.mark.parametrize("a, defaults", [
    # the bass walks in b, so the song's bass style does something
    ({"voicing": "dense"}, {"bass": {"style": "walking"}}),
    # the library groove's fills play in b; a silences its drums and asked for no fills
    ({"perc": {"main": ""}}, {"perc": {"main_key": "funk:4/4:med", "fill_rate": 0.1}}),
])
def test_a_default_that_plays_somewhere_isnt_warned_about_where_it_doesnt(a, defaults):
    assert A.build_spec(_two_sections(a, defaults=defaults)).warnings == []


def test_settings_that_are_used_say_nothing():
    a = {"chord_interrupters": ["ec,er"], "chord_fill_rate": 0.5, "perc": {"main": "qb,qc"},
         "bass": {"style": "root", "lock_kick": True}, "satb": "counterpoint"}
    assert A.build_spec(_two_sections(a)).warnings == []


def test_transition_crash_added_at_next_section_downbeat():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q", "perc": {"main": "qk,qk,qk,qk"}},
        "sections": [
            {"name": "a", "beats": 4, "keys": "C::maj",
             "transition": {"crash": True}},
            {"name": "b", "beats": 4, "keys": "G::maj"},
        ],
    }
    spec = A.build_spec(raw)
    events, total = A.build_events(spec)
    crash_note = get_drum_map()["j"]
    crash_whens = [e.when for e in events if isinstance(e, DrumHits)
                   for hit in e.hits if hit.note == crash_note]
    assert any(w == pytest.approx(4.0) for w in crash_whens)


# --- Thread 1d: dynamics arc (per-section intensity) ----------------------

def test_intensity_lookup_matches_section_boundaries():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q"},
        "sections": [
            {"name": "a", "beats": 4, "keys": "C::maj",
             "dynamics": {"intensity": 0.6}},
            {"name": "b", "beats": 4, "keys": "G::maj",
             "dynamics": {"intensity": 1.2}},
        ],
    }
    spec = A.build_spec(raw)
    lookup = A.intensity_lookup(spec)
    assert lookup(0.0) == pytest.approx(0.6)
    assert lookup(3.9) == pytest.approx(0.6)
    assert lookup(4.0) == pytest.approx(1.2)   # section b starts here
    assert lookup(7.9) == pytest.approx(1.2)
    assert lookup(100.0) == pytest.approx(1.2)  # past the end: last section


def test_intensity_lookup_defaults_to_one():
    spec = A.build_spec(RAW)  # no 'dynamics' set anywhere
    lookup = A.intensity_lookup(spec)
    assert lookup(0.0) == pytest.approx(1.0)
    assert lookup(10.0) == pytest.approx(1.0)


def test_dynamics_scales_perc_fill_rate():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q",
                     "perc": {"main": "qk,qk,qk,qk",
                              "interrupters": ["ek,ek,ek,ek,ek,ek,ek,ek"],
                              "fill_rate": 0.5}},
        "sections": [
            {"name": "quiet", "beats": 4, "keys": "C::maj",
             "dynamics": {"intensity": 0.0}},
        ],
    }
    spec = A.build_spec(raw)
    events, _ = A.build_events(spec)
    # intensity 0.0 * fill_rate 0.5 => no interrupter fills should fire, so
    # every drum slot should be a plain quarter-note kick from the main
    # pattern (4 beats of section / 1 beat per main-pattern slot = 4)
    drum_events = [e for e in events if isinstance(e, DrumHits)]
    assert len(drum_events) == 4


def test_render_events_intensity_at_scales_velocity(tmp_path):
    quiet_out = str(tmp_path / "quiet.mid")
    loud_out = str(tmp_path / "loud.mid")

    def make_events():
        return [BlockChord(0.0, 1.0, (60, 64, 67, 48))]

    for out_path, factor in ((quiet_out, 0.4), (loud_out, 1.0)):
        midi = MidiOut(120, out_path, vel_mode_chords="uniform",
                            split_stems=True)
        render_events(midi, make_events(), intensity_at=lambda w: factor)
        midi.flush_to_end(1.0)
        midi.save()

    import mido
    def max_velocity(path):
        mid = mido.MidiFile(path)
        return max((m.velocity for tr in mid.tracks for m in tr
                    if m.type == "note_on"), default=0)

    assert max_velocity(quiet_out) < max_velocity(loud_out)


# --- Thread 1e: `length: {seconds}` target ---------------------------------

def _spec_seconds(spec: A.SongSpec) -> float:
    """Total real-world duration of a spec's sections, from beats + tempo."""
    total = 0.0
    for sec in spec.sections:
        chord_len = DUR_MAP[sec["chord_length"]]
        seq_len = len(key_roots(sec["keys"]))
        beats = A._section_beats(sec, seq_len, chord_len)
        total += beats * 60.0 / sec["tempo"]
    return total


def test_length_seconds_loops_and_trims_to_target():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q"},
        "length": {"seconds": 10.0},
        "sections": [
            {"name": "a", "beats": 8, "keys": "C::maj"},   # 8 beats @120bpm = 4s
            {"name": "b", "beats": 8, "keys": "G::maj"},   # 8 beats @120bpm = 4s
        ],
    }
    spec = A.build_spec(raw)
    assert _spec_seconds(spec) == pytest.approx(10.0)
    # a, b, then a-loop2 trimmed to exactly the remaining 2 seconds
    names = [s["name"] for s in spec.sections]
    assert names == ["a", "b", "a-loop2"]
    assert spec.sections[-1]["beats"] == pytest.approx(4.0)  # 2s @120bpm = 4 beats


def test_a_song_in_beats_stops_at_the_longest_take_with_a_warning():
    # 12000 beats at 120 is 6000 seconds, past the limit.
    raw = {"tempo": 120, "sections": [{"name": "a", "keys": "C::maj7", "beats": 7200},
                                      {"name": "b", "keys": "F::maj7", "beats": 4800}]}
    spec = A.build_spec(raw)
    assert A.song_seconds(spec) == pytest.approx(MAX_SECONDS)
    assert [sec["beats"] for sec in spec.sections] == [7200, 3600]
    assert spec.warnings == ["The song lasts 6000 seconds, above the maximum: it stops at 5400."]
    assert A.build_spec({**raw, "sections": raw["sections"][:1]}).warnings == []


def test_length_seconds_respects_per_section_tempo():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q"},
        "length": {"seconds": 8.0},
        "sections": [
            {"name": "slow", "beats": 4, "tempo": 60, "keys": "C::maj"},  # 4 beats @60 = 4s
        ],
    }
    spec = A.build_spec(raw)
    assert _spec_seconds(spec) == pytest.approx(8.0)
    assert len(spec.sections) == 2  # one full pass + a trimmed loop


# --- Thread 4c: per-section mix/FX (reverb/chorus CC) ----------------------

def test_mix_emits_cc_events_per_voice_and_drums():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q"},
        "sections": [
            {"name": "a", "beats": 4, "keys": "C::maj",
             "mix": {"bass": {"reverb": 40}, "soprano": {"chorus": 20},
                     "drums": {"reverb": 10, "chorus": 5}}},
        ],
    }
    spec = A.build_spec(raw)
    events, _ = A.build_events(spec)
    cc_events = {(e.target, e.control, e.value) for e in events if isinstance(e, Control)}
    assert ("bass", 91, 40) in cc_events
    assert ("soprano", 93, 20) in cc_events
    assert ("drums", 91, 10) in cc_events
    assert ("drums", 93, 5) in cc_events


def test_mix_absent_emits_no_cc_events():
    spec = A.build_spec(RAW)  # no 'mix' anywhere
    events, _ = A.build_events(spec)
    assert not any(isinstance(e, Control) for e in events)


def test_mix_vol_and_pan_emit_cc7_and_cc10():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q"},
        "sections": [
            {"name": "a", "beats": 4, "keys": "C::maj",
             "mix": {"bass": {"vol": 105, "pan": 64},
                     "soprano": {"pan": 84},
                     "drums": {"vol": 110}}},
        ],
    }
    spec = A.build_spec(raw)
    events, _ = A.build_events(spec)
    cc_events = {(e.target, e.control, e.value) for e in events if isinstance(e, Control)}
    assert ("bass", 7, 105) in cc_events
    assert ("bass", 10, 64) in cc_events
    assert ("soprano", 10, 84) in cc_events
    assert ("drums", 7, 110) in cc_events


def test_render_events_dispatches_cc_to_midiout(monkeypatch):
    midi = MidiOut(120, split_stems=True)
    calls = []
    monkeypatch.setattr(midi, "control_change_at",
                        lambda voice, control, value, when: calls.append(
                            ("voice", voice, control, value, when)))
    monkeypatch.setattr(midi, "drum_control_change_at",
                        lambda control, value, when: calls.append(
                            ("drums", control, value, when)))
    events = [Control(2.0, "bass", 91, 64), Control(2.0, "drums", 93, 32)]
    render_events(midi, events)
    assert ("voice", "bass", 91, 64, 2.0) in calls
    assert ("drums", 93, 32, 2.0) in calls


# --- Thread 3 v2: bass locked to kick + ghost notes ------------------------

def test_bass_lock_kick_aligns_bass_onsets_to_kick_hits():
    raw = {
        "title": "t", "tempo": 120,
        # chord_length "w" keeps all four beats as one chord slot, so both
        # kicks land in the same slot and the lock isn't muddied by the
        # per-slot coverage fallback (see build_bass_line's kick_times).
        "defaults": {"chord_length": "w",
                     "perc": {"main": "qb,qc,qb,qc"}},
        "sections": [
            {"name": "a", "beats": 4, "keys": "C::maj",
             "bass": {"style": "root", "step": 0.25, "lock_kick": True}},
        ],
    }
    spec = A.build_spec(raw)
    events, _ = A.build_events(spec)
    bass_whens = sorted(e.when for e in events
                        if isinstance(e, Note) and e.voice == "bass")
    # "qb,qc,qb,qc" puts kicks on beats 0 and 2 (quarter-note pattern)
    assert bass_whens == [0.0, 2.0]


def test_bass_without_lock_kick_uses_even_step():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q",
                     "perc": {"main": "qb,qc,qb,qc"}},
        "sections": [
            {"name": "a", "beats": 4, "keys": "C::maj",
             "bass": {"style": "root", "step": 1.0, "lock_kick": False}},
        ],
    }
    spec = A.build_spec(raw)
    events, _ = A.build_events(spec)
    bass_whens = sorted(e.when for e in events
                        if isinstance(e, Note) and e.voice == "bass")
    assert bass_whens == [0.0, 1.0, 2.0, 3.0]


def test_perc_ghost_rate_fills_empty_16ths():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q",
                     "perc": {"main": "qb,qr,qb,qr",
                              "ghost_rate": 1.0, "ghost_note": "c"}},
        "sections": [
            {"name": "a", "beats": 4, "keys": "C::maj"},
        ],
    }
    spec = A.build_spec(raw)
    events, _ = A.build_events(spec)
    drum_hits = [e.hits for e in events if isinstance(e, DrumHits)]
    snare_note = get_drum_map()["c"]
    ghost_hits = [h for hits in drum_hits for h in hits
                 if h.note == snare_note and h.vel_offset < 0]
    assert len(ghost_hits) == 14  # at rate=1.0, every 16th but the two kicks


def test_perc_ghost_rate_zero_is_default_noop():
    spec = A.build_spec(RAW)  # no ghost_rate anywhere
    events, _ = A.build_events(spec)
    for e in events:
        if isinstance(e, DrumHits):
            assert all(hit.vel_offset >= 0 for hit in e.hits)


# --- Thread 2: lead/hook generator (5th voice) ------------------------------

LEAD_RAW = {
    "title": "t", "tempo": 120,
    "defaults": {"chord_length": "q"},
    "sections": [
        {"name": "verse", "beats": 8, "keys": "C::maj, F::maj"},
        {"name": "chorus", "beats": 8, "keys": "G::maj, C::maj",
         "lead": {"instrument": "sax", "motif": "q1 q3 q5 qr",
                  "rests": 0.0}},
    ],
}


def test_lead_section_emits_lead_voice_and_program():
    import random
    random.seed(1)
    spec = A.build_spec(LEAD_RAW)
    assert spec.with_lead is True
    events, _ = A.build_events(spec)
    lead_notes = [(e.when, e.pitch) for e in events
                  if isinstance(e, Note) and e.voice == "lead"]
    assert lead_notes
    # lead only plays in the chorus (beats 8..16)
    assert all(8.0 <= w < 16.0 for w, _ in lead_notes)
    sax = resolve_instrument("sax")
    assert Program(8.0, "lead", sax) in events


def test_lead_keeps_full_satb_underneath():
    import random
    random.seed(1)
    spec = A.build_spec(LEAD_RAW)
    events, _ = A.build_events(spec)
    chorus_voices = {e.voice for e in events
                     if isinstance(e, Note) and e.when >= 8.0}
    assert {"soprano", "alto", "tenor", "bass", "lead"} <= chorus_voices


def test_spec_without_lead_has_with_lead_false():
    spec = A.build_spec(RAW)
    assert spec.with_lead is False


def test_lead_render_puts_notes_on_lead_channel(tmp_path):
    import random
    random.seed(1)
    spec = A.build_spec(LEAD_RAW)
    out = str(tmp_path / "song.mid")
    A.render(spec, out)
    import mido
    from musicgen.notes import LEAD_CH
    mid = mido.MidiFile(out)
    lead_notes = [m for tr in mid.tracks for m in tr
                  if m.type == "note_on" and m.velocity > 0
                  and m.channel == LEAD_CH]
    assert lead_notes


def test_lead_render_with_stems_writes_lead_stem(tmp_path):
    import random
    random.seed(1)
    spec = A.build_spec(LEAD_RAW)
    out = str(tmp_path / "song.mid")
    A.render(spec, out, stems=True)
    assert (tmp_path / "song_lead.mid").exists()


def test_transition_crash_skipped_on_last_section():
    raw = {
        "title": "t", "tempo": 120,
        "defaults": {"chord_length": "q", "perc": {"main": "qk,qk,qk,qk"}},
        "sections": [
            {"name": "a", "beats": 4, "keys": "C::maj",
             "transition": {"crash": True}},
        ],
    }
    spec = A.build_spec(raw)
    events, total = A.build_events(spec)
    crash_note = get_drum_map()["j"]
    assert not any(hit.note == crash_note for e in events
                  if isinstance(e, DrumHits) for hit in e.hits)


# --- bare roots ---------------------------------------------------------------

def _chart(**section):
    spec = A.build_spec({"defaults": {"chord_length": "q"}, "sections": [
        {"name": "a", "keys": "C, Am, F", "chords": ["triads", "sevenths", "quartal"],
         "chords_order": "random", **section}]})
    return A._section(spec.sections[0], spec, None, random.Random(2))


def test_bare_roots_choose_a_chord_family_on_every_pass():
    passes = _chart(repeat=8)
    assert (len(passes.chords), passes.chart_len) == (24, 3)
    labels = [c.label for c in passes.chords]
    assert len({tuple(labels[i:i + 3]) for i in range(0, 24, 3)}) > 1
    assert passes.chords[:3] == _chart(repeat=1).chords    # the first pass is as it was


def test_bare_roots_cover_a_section_that_stops_mid_pass():
    assert len(_chart(beats=4).chords) == 6                 # 4 beats: one pass and a bit


def test_explicit_chords_are_one_pass_however_long_the_section():
    assert len(_chart(keys="C::maj7, F::maj7", repeat=8).chords) == 2


# --- what a section can do that a groove can ----------------------------------

def _drum_starts(song, note=None):
    """When drums are hit (``note``'s, or any), per section."""
    spec = A.build_spec(song)
    events, _ = A.build_events(spec, random.Random(1))
    return [e.when for e in events if isinstance(e, DrumHits)
            and (note is None or any(h.note == note for h in e.hits))]


def _perc_song(defaults, *sections):
    return {"defaults": {"chord_length": "w", "perc": defaults},
            "sections": [{"name": f"s{i}", "keys": "C::maj", "perc": perc}
                         for i, perc in enumerate(sections)]}


KICK, SNARE = 36, 38


@pytest.mark.parametrize("inherited", [
    {"main": "qb"}, {"main_key": "funk:4/4:med"}, {"stages": ["4:qb"]},
    {"main": "qb", "main_key": "funk:4/4:med", "stages": ["4:qb"]}])
@pytest.mark.parametrize("own, kicks, snares", [
    ({"main": ""}, [], []), ({"main": "qc"}, [], [0.0, 1.0, 2.0, 3.0]),
    ({"stages": ["4:hc"]}, [], [0.0, 2.0])])
def test_a_sections_own_groove_replaces_the_inherited_one(inherited, own, kicks, snares):
    song = _perc_song(inherited, own)
    assert (_drum_starts(song, KICK), _drum_starts(song, SNARE)) == (kicks, snares)


def test_a_library_groove_replaces_inherited_stages():
    by_name = _drum_starts(_perc_song({"stages": ["4:hc"]}, {"main_key": "funk:4/4:med"}))
    assert by_name == _drum_starts(_perc_song({}, {"main_key": "funk:4/4:med"})) != []


def test_a_section_that_only_changes_the_fill_rate_keeps_the_groove():
    assert _drum_starts(_perc_song({"stages": ["4:hb"]}, {"fill_rate": 0.1})) == [0.0, 2.0]


def test_a_form_entry_can_replace_its_blocks_groove():
    song = {"defaults": {"chord_length": "w"},
            "blocks": {"a": {"keys": "C::maj", "perc": {"main_key": "funk:4/4:med"}}},
            "form": [{"a": {"perc": {"main": "wb"}}}]}
    assert _drum_starts(song) == [0.0]


def test_intensity_scales_a_moving_fill_rate():
    sec = A.build_spec({"sections": [{"name": "a", "keys": "C", "dynamics": {"intensity": 0.5},
                                      "perc": {"stages": ["4:qb"], "fill_rate": "0.2:1"}}]}).sections[0]
    rate = A._drums(sec, None, None, span=4.0).fill_rate
    assert (at(rate, 0.0), at(rate, 2.0), at(rate, 4.0)) == pytest.approx((0.1, 0.3, 0.5))


def test_a_dense_section_between_four_voice_ones_keeps_time():
    spec = A.build_spec({"defaults": {"chord_length": "w"}, "sections": [
        {"name": "a", "keys": "C::maj9"}, {"name": "b", "keys": "C::maj9", "voicing": "dense"},
        {"name": "c", "keys": "C::maj9"}]})
    starts = {}
    for track in A.build_midi(spec).mid.tracks:
        when = 0
        for msg in track:
            when += msg.time
            if msg.type == "note_on" and msg.velocity:
                starts.setdefault(when / 480, set()).add(msg.channel)
    assert starts == dict.fromkeys((0.0, 4.0, 8.0), {0, 1, 2, 3})


@pytest.mark.parametrize("own", [
    {}, {"main": "qc"}, {"main_key": "funk:4/4:med"}, {"stages": ["4:qc"]},
    {"main": "qc", "ghost_rate": 1.0}])
def test_no_perc_silences_every_section_whatever_it_says(own):
    song = _perc_song({"main": "qb"}, own, {"main": "qb"})
    song["sections"][0]["transition"] = {"fill": 4, "crash": True}
    assert _drum_starts(song)
    silent = A.build_events(A.build_spec(song, no_perc=True), random.Random(1))[0]
    assert not [e for e in silent if isinstance(e, DrumHits)]
