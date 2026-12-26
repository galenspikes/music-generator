"""generator_api: the web layer's generation seam. ``generate(spec)`` turns a
JSON spec into MIDI in memory, ``validate(spec)`` reports whether it would,
and ``generate_song(doc)`` renders an in-memory song document. Every failure
leaves as a classified GenerationError.

Its neighbours have their own files: test_param_schema.py (spec ↔ flags),
test_results.py (the result types), test_errors.py (classification),
test_token_inspect.py (the editors' token descriptions) and test_storage.py
(songs and presets)."""

import io
import logging
import random
from pathlib import Path

import mido
import pytest
import yaml

from musicgen import arrangement
from musicgen.events import render_events
from musicgen.midiout import MidiOut
from musicgen.web.param_schema import feel_controls, parameter_schema, song_values
from musicgen.web import generator_api as api
from musicgen.web import storage
import music_generator as mg
from musicgen.web.generation_errors import GenerationError
from musicgen.notes import DRUM_CH

# Drums with fills, so a take has something for the seed to decide.
FLAT = {"keys": "C::maj7, A::min9, G::13", "seconds": 8, "bpm": 120, "seed": 1,
        "perc_main": "qk, eh, qs, eh", "perc_interrupters": ["qk,er,qs,er"],
        "perc_fill_rate": 0.5}
TUNE = "tests/songs/tune.yml"


def notes(data: bytes):
    return [m for tr in mido.MidiFile(file=io.BytesIO(data)).tracks for m in tr
            if m.type == "note_on" and m.velocity > 0]


def failure(spec) -> GenerationError:
    with pytest.raises(GenerationError) as info:
        api.generate(spec)
    return info.value


# --- generate: the flat (ostinato) path ------------------------------------------

class TestGenerateFlat:
    def test_a_progression_renders_satb_and_drums(self):
        r = api.generate(FLAT)
        assert r.midi[:4] == b"MThd"
        assert (r.mode, r.duration_seconds) == ("progression", 8)
        assert {"soprano", "alto", "tenor", "bass", "drums"} <= {t.name for t in r.tracks}
        assert all(t.notes > 0 for t in r.tracks)

    @pytest.mark.parametrize("extra, mode", [
        ({"random_roots": True}, "random-roots"),
        ({"keys": ""}, "progression"),             # no keys holds the home chord
        ({"full_progression": True}, "full-progression"),
    ])
    def test_the_mode_names_the_kind_of_take(self, extra, mode):
        assert api.generate({**FLAT, **extra}).mode == mode

    def test_dense_voicing_is_one_ensemble_track(self):
        names = [t.name for t in api.generate({**FLAT, "voicing": "dense"}).tracks]
        assert "ensemble" in names and "soprano" not in names

    def test_string_values_are_coerced_like_cli_flags(self):
        r = api.generate({"keys": "C::maj7", "seconds": "2", "bpm": "120", "seed": "4"})
        assert r.duration_seconds == 2.0

    def test_unknown_spec_keys_are_ignored(self):
        assert api.generate({**FLAT, "not_a_flag": 1}).midi == api.generate(FLAT).midi

    def test_a_seed_makes_it_deterministic(self):
        assert api.generate(FLAT).midi == api.generate(FLAT).midi
        assert api.generate({**FLAT, "seed": 2}).midi != api.generate(FLAT).midi

    def test_no_perc_silences_the_drums(self):
        assert not any(m.channel == DRUM_CH for m in notes(api.generate(
            {**FLAT, "no_perc": True}).midi))

    def test_vamp_holds_one_chord(self):
        r = api.generate({"vamp": "C::maj7", "seconds": 4, "seed": 1})
        assert {m.note % 12 for m in notes(r.midi) if m.channel != DRUM_CH} <= {0, 4, 7, 11}

    def test_the_take_carries_a_normalized_envelope(self):
        envelope = api.generate(FLAT).envelope
        assert len(envelope) == 60
        assert all(0.0 <= v <= 1.0 for v in envelope) and max(envelope) == 1.0

    @pytest.mark.parametrize("spec", [
        {"perc_main": "qb, eg", "perc_fill_rate": 1, "perc_interrupters": [""]},
        {"perc_stages": ["8:qb,eg|,"], "perc_fill_rate": 1},
        {"chord_fill_rate": 1, "chord_interrupters": [" "]},
    ])
    def test_an_empty_motif_is_no_motif(self, spec):
        # it lasts no time, so a piece built of nothing else would never end
        without = {k: [] if "interrupters" in k else v for k, v in spec.items()}
        if "perc_stages" in spec:
            without["perc_stages"] = ["8:qb,eg"]
        assert api.generate({**FLAT, **spec}).midi == api.generate({**FLAT, **without}).midi

    def test_nothing_is_written_to_the_output_folder(self):
        # where the CLI would put it; other tests may be writing next to it
        api.generate({**FLAT, "out": "_itest_api_take"})
        assert not (mg.MIDI_DIR / "_itest_api_take").exists()


# --- generate: the song path ------------------------------------------------------

# Uses every song default the rack can override, through a feel and by name.
SONG = """
title: Everything
tempo: 90
defaults:
  tempo: 100
  feel: funk
  instrument: strings
  voices: {bass: 33}
  swing: 0.4
  pan_spread: 0.5
  satb: block
  chord_length: q
  bass: {style: walking, step: 1.0}
  perc: {main: "qb, er, eb, qc, qr", interrupters: ["ec,ec,qb"], fill_rate: 0.3}
sections:
  - {name: A, keys: "C::maj7, F::maj7", bars: 4}
  - {name: B, keys: "D::min7, G::13", bars: 4, tempo: 120, perc: {pocket: {b: 0.02}}}
"""


@pytest.fixture
def song_file(tmp_path):
    path = tmp_path / "everything.yml"
    path.write_text(SONG)
    return str(path)


def rack(path):
    """What the web app posts after loading a song: every control."""
    defaults = {p["name"]: p["default"] for p in parameter_schema()}
    song = yaml.safe_load(Path(path).read_text())
    return {**defaults, **song_values(song), "song": path, "seed": 7}


def as_written(path):
    """The song rendered by the engine with no overrides at all."""
    spec = arrangement.load_spec(path, vel_mode_chords="uniform", vel_mode_drums="uniform")
    rng = random.Random(7)
    events, total = arrangement.build_events(spec, rng=rng)
    midi = MidiOut(spec.tempo, split_stems=True, pan_spread=spec.pan_spread,
                   with_lead=spec.with_lead, rng=rng)
    render_events(midi, events, intensity_at=arrangement.intensity_lookup(spec),
                  swing_at=arrangement.swing_lookup(spec))
    midi.flush_to_end(total)
    return midi.to_bytes()


class TestGenerateSong:
    def test_a_song_file_renders_as_a_song(self):
        r = api.generate({"song": TUNE})
        assert (r.midi[:4], r.mode) == (b"MThd", "song")
        assert r.duration_seconds > 0 and len(r.envelope) == 60

    @pytest.mark.parametrize("feel", ["tight", "laidback", "swing", "funk"])
    def test_a_feel_pressed_on_the_rack_plays_as_the_song_file_naming_it(self, feel):
        # The rack's feel buttons set what feel_controls() gives: over a song with
        # no feel, that has to play as the same song with `feel:` in its file.
        plain = ("title: Felt\ntempo: 100\ndefaults: {perc: {main: 'eb,eg,ec,eg'}}\n"
                 "sections:\n  - {name: A, keys: 'C::maj7, F::maj7', bars: 2}\n")
        named = plain.replace("defaults: {", f"defaults: {{feel: {feel}, ")
        pressed = api.generate({"song_yaml": plain, "seed": 3, **feel_controls()[feel]})
        assert pressed.midi == api.generate({"song_yaml": named, "seed": 3}).midi
        if feel != "tight":
            assert pressed.midi != api.generate({"song_yaml": plain, "seed": 3}).midi

    def test_the_racks_voice_sounds_are_the_songs_whole_list(self):
        # The S·A·T·B boxes show a song's voices; what they hold is the song-wide
        # list, so a box emptied on the rack plays the Sound, as it says.
        song = yaml.safe_dump({"defaults": {"instrument": "strings", "voices": {
            "soprano": 40, "bass": 43}}, "sections": [{"name": "A", "keys": "C", "bars": 1}]})
        rack = {**song_values(yaml.safe_load(song)), "song_yaml": song, "seed": 1}
        assert sorted(rack["voice_instrument"]) == ["bass=43", "soprano=40"]

        def first_programs(spec):
            heard = {}
            for track in mido.MidiFile(file=io.BytesIO(api.generate(spec).midi)).tracks:
                for m in track:
                    if m.type == "program_change":
                        heard.setdefault(m.channel, m.program)
            return [heard[ch] for ch in range(4)]

        assert first_programs(rack) == [40, 48, 48, 43]
        assert first_programs({**rack, "voice_instrument": ["soprano=73"]}) == [73, 48, 48, 48]
        assert first_programs({**rack, "voice_instrument": []}) == [48, 48, 48, 48]

    def test_inline_song_yaml_needs_no_file(self):
        # The Song editor's path: raw song.yml text, never written anywhere durable.
        r = api.generate({"song_yaml": "title: Inline\ntempo: 100\n"
                                       "sections:\n  - {name: A, keys: 'C::maj7, F::maj7'}\n"})
        assert r.mode == "song" and notes(r.midi)

    def test_no_perc_overrides_the_songs_own_drums(self):
        # gap-analysis I1: a truthy check used to drop no_perc on the song path.
        assert any(m.channel == DRUM_CH for m in notes(api.generate({"song": TUNE}).midi))
        silenced = api.generate({"song": TUNE, "no_perc": True})
        assert not any(m.channel == DRUM_CH for m in notes(silenced.midi))

    def test_a_song_takes_grooves_and_letters_from_the_library_asked_for(self, tmp_path):
        library = tmp_path / "mine.json"
        library.write_text('{"drum_map": {"b": 64}, "groups": {"mine": {"main": ["qb,qc"]}}}')
        song = yaml.safe_dump({"sections": [
            {"name": "A", "keys": "C", "bars": 1, "perc": {"main_key": "mine"}}]})
        r = api.generate({"song_yaml": song, "perc_lib": str(library)})
        assert {m.note for m in notes(r.midi) if m.channel == DRUM_CH} == {64, 38}
        assert "'mine' isn't in the percussion library" in str(failure({"song_yaml": song}))

    def test_no_perc_silences_a_section_with_its_own_drums(self):
        song = yaml.safe_dump({"sections": [{"name": "A", "keys": "C", "perc": {"main": "qb"}}]})
        assert "drums" in {t.name for t in api.generate({"song_yaml": song}).tracks if t.notes}
        silenced = api.generate({"song_yaml": song, "no_perc": True})
        assert not any(m.channel == DRUM_CH for m in notes(silenced.midi))

    def test_a_song_left_alone_on_the_rack_keeps_its_own_settings(self, song_file):
        # The web app posts every control on every render. Untouched ones hold
        # the song's own values, so they must not count as overrides: the
        # section's extra pocket and tempo still merge with the song's.
        assert api.generate(rack(song_file)).midi == as_written(song_file)

    @pytest.mark.parametrize("path", [TUNE, *map(str, sorted(Path("songs").glob("*.yml")))])
    def test_every_shipped_song_plays_as_written_from_the_rack(self, path):
        assert api.generate(rack(path)).midi == as_written(path)

    def test_settings_absent_from_the_spec_stay_the_songs_own(self, song_file):
        assert api.generate({"song": song_file, "seed": 7}).midi == as_written(song_file)

    @pytest.mark.parametrize("change", [
        {"bpm": 140}, {"swing": 0.0}, {"pan_spread": 0.0}, {"instrument": "organ"},
        {"bass_lock_kick": False}, {"perc_ghost_rate": 0.0}, {"perc_pocket": "c:0.1"},
        {"voice_instrument": ["bass=organ"]}, {"satb_style": "arpeggio"}, {"perc_main": ""}])
    def test_a_control_moved_off_the_songs_value_overrides_it(self, song_file, change):
        assert api.generate({**rack(song_file), **change}).midi != as_written(song_file)

    def test_a_song_with_a_typo_says_so(self):
        with pytest.raises(GenerationError, match="Did you mean 'walking'") as info:
            api.generate({"song_yaml": "sections: [{keys: C, bass: {style: wlaking}}]"})
        assert (info.value.error_type, info.value.code) == ("invalid_song", "ERR_SONG_002")
        assert info.value.suggestion

    def test_a_song_path_from_another_machine_plays_the_library_song(self, monkeypatch):
        monkeypatch.setattr(storage, "SONGS_DIR", Path(TUNE).resolve().parent)
        elsewhere = {"song": "/Users/someone/music-generator/songs/tune.yml", "seed": 3}
        assert api.generate(elsewhere).midi == api.generate({"song": TUNE, "seed": 3}).midi

    def test_the_length_bounds_do_not_apply_to_songs(self):
        assert api.generate({"song": TUNE, "seconds": 10**6}).mode == "song"


    @pytest.mark.parametrize("generate", [
        lambda song: api.generate({"song_yaml": yaml.safe_dump(song)}),
        # as the rack posts it, with the song's own (limited) values
        lambda song: api.generate({**song_values(song), "song_yaml": yaml.safe_dump(song)}),
        api.generate_song,
    ])
    def test_an_out_of_range_number_warns_once(self, generate):
        result = generate({"defaults": {"swing": 5}, "sections": [{"name": "A", "keys": "C"}]})
        assert result.warnings == ["defaults.swing: 5 is above the maximum, using 0.75."]

    # A song that uses everything the rack can change in one...
    SONG = yaml.safe_dump({
        "defaults": {"satb": "counterpoint", "chord_length": "q",
                     "bass": {"style": "walking"},
                     "chord_interrupters": ["ec,er"], "chord_fill_rate": 0.5,
                     "perc": {"main": "qb, qr, qc, qr", "interrupters": ["eb,eb,eb,eb"],
                              "stages": ["8:qb,qg|eg,eg"],
                              "fill_rate": 0.5, "ghost_rate": 0.5}},
        "sections": [{"name": "A", "keys": "C, F, G, Am", "bars": 8}]})
    # ...and a different value for every control.
    CHANGES = {
        "keys": "D::min7", "random_roots": True, "full_progression": True,
        "chords": ["quartal"], "chords_order": "random",
        "instrument": "organ", "voice_instrument": ["bass=organ"], "bass_style": "root",
        "bass_step": 0.25, "bass_lock_kick": True, "bpm": 90, "chord_len": "h",
        "chord_interrupters": ["sr,sc"], "satb_style": "block", "voicing": "dense",
        "counterpoint_step": 1.0, "counterpoint_suspension_prob": 0.9,
        "counterpoint_anticipation_prob": 0.9, "perc_main": "qc, qb", "no_perc": True,
        "perc_interrupters": ["qc,qc"], "perc_main_key": "funk:4/4:med",
        "perc_intr_keys": ["funk:4/4:med"], "perc_stages": ["4:qc|qb"],
        "perc_fill_curve": "0:1", "perc_ghost_rate": 1.0, "perc_ghost_note": "d",
        "perc_pocket": "c:0.1", "perc_fill_rate": 0.0, "velocity_mode_chords": "human",
        "velocity_mode_drums": "human", "chord_fill_rate": 1.0, "seconds": 5, "seed": 9,
        "split_stems": False, "swing": 0.5, "pan_spread": 1.0, "lead": True,
        "lead_instrument": "flute", "lead_motif": "q1 e2 e3 h5", "lead_density": 0.9,
        "lead_rests": 0.9, "lead_register": "low", "mix": ["soprano.pan=10"],
    }

    def test_the_rack_says_which_controls_change_a_song(self):
        rack = {**{p["name"]: p["default"] for p in parameter_schema()},
                **song_values(yaml.safe_load(self.SONG)), "song_yaml": self.SONG, "seed": 5}
        assert set(self.CHANGES) == {p["name"] for p in parameter_schema()}
        untouched = api.generate(rack).midi
        works = {name for name, value in self.CHANGES.items()
                 if api.generate({**rack, name: value}).midi != untouched}
        assert works == {p["name"] for p in parameter_schema() if p["applies_to_songs"]}


# --- generate: failures -----------------------------------------------------------

class TestGenerateErrors:
    @pytest.mark.parametrize("spec, error_type, code", [
        ({"keys": "ZZ::maj7"}, "invalid_chord", "ERR_CHORD_001"),
        ({"keys": "C::definitely_not_a_recipe"}, "invalid_recipe", "ERR_CHORD_002"),
        ({"keys": "C", "perc_main": "q9"}, "invalid_drum", "ERR_PERC_001"),
        ({"keys": "C", "voice_instrument": ["nonsense"]}, "invalid_argument", "ERR_ARG_003"),
        ({"song": "songs/no-such-song.yml"}, "invalid_song", "ERR_SONG_003"),
        ({"song_yaml": "sections: ["}, "invalid_song", "ERR_SONG_002"),
        ({"keys": "C", "perc_main": "qb[loud]"}, "invalid_syntax", "ERR_SYNTAX_000"),
        ({"keys": "C", "perc_stages": ["x:qb"]}, "invalid_argument", "ERR_ARG_003"),
        ({"keys": "C", "perc_main_key": "no-such-groove"}, "invalid_argument", "ERR_ARG_003"),
        ({"keys": "C", "perc_lib": "no-such-file.json"}, "invalid_argument", "ERR_ARG_003"),
    ])
    def test_failures_are_classified(self, spec, error_type, code):
        err = failure({"seconds": 4, **spec})
        assert (err.error_type, err.code) == (error_type, code)
        assert str(err) and err.suggestion

    def test_a_bad_root_suggests_the_valid_ones(self):
        assert "C, Db, D" in failure({"keys": "ZZ::maj7"}).suggestion

    def test_an_untyped_engine_error_names_its_type(self, monkeypatch):
        def broken(spec):
            raise ValueError("no such luck")
        monkeypatch.setattr(api, "_generate_impl", broken)
        assert str(failure({})) == "ValueError: no such luck"

    @pytest.mark.parametrize("spec, seconds, warning", [
        # found by fuzzing: seconds=-1.5 used to 'succeed' with a negative duration
        ({"seconds": -1.5}, 1, "seconds: -1.5 is below the minimum, using 1."),
        ({"seconds": 10**6}, 600, "seconds: 1e+06 is above the maximum, using 600."),
        ({"seconds": 4, "bpm": 0}, 4, "bpm: 0 is below the minimum, using 20."),
        ({"seconds": 4, "swing": 5}, 4, "swing: 5 is above the maximum, using 0.75."),
        ({"seconds": 4, "perc_main": "qb,qc", "perc_pocket": "c:-1"}, 4, "perc_pocket: -1 is below the minimum, using 0."),
    ])
    def test_out_of_range_plays_at_the_limit_with_a_warning(self, spec, seconds, warning):
        r = api.generate({"keys": "C", "seed": 1, **spec})
        assert (r.duration_seconds, r.warnings) == (seconds, [warning])

    def test_the_bounds_themselves_are_allowed(self):
        assert api.generate({"keys": "C", "seconds": 600, "bpm": 40, "seed": 1}
                            ).duration_seconds == 600
        assert api.generate({"keys": "C", "seconds": 1, "bpm": 960, "seed": 1}).midi

    def test_a_bare_engine_generation_error_is_classified_from_its_message(self, monkeypatch):
        def bare(spec):
            raise GenerationError("Bad key 'Q'")
        monkeypatch.setattr(api, "_generate_impl", bare)
        err = failure({})
        assert (err.error_type, err.code) == ("invalid_chord", "ERR_CHORD_001")
        assert isinstance(err.__cause__, GenerationError)

    def test_an_argparse_exit_becomes_a_generation_error(self, monkeypatch):
        def exits(spec):
            raise SystemExit("")
        monkeypatch.setattr(api, "_generate_impl", exits)
        assert str(failure({})) == "invalid arguments"

    def test_a_failure_is_logged_with_the_spec_hash(self, caplog):
        with caplog.at_level(logging.ERROR, logger="musicgen.web.generator_api"):
            failure({"keys": "ZZ"})
        (record,) = caplog.records
        assert "code=ERR_CHORD_001" in record.getMessage()
        assert f"spec={api._spec_hash({'keys': 'ZZ'})}" in record.getMessage()


# --- validate ---------------------------------------------------------------------

class TestValidate:
    def test_a_good_spec_is_ok(self):
        assert api.validate({"keys": "C::maj7", "seconds": 4}).as_dict() == {
            "ok": True, "error": None, "suggestion": None, "error_type": None}

    def test_a_bad_spec_says_what_is_wrong(self):
        v = api.validate({"keys": "ZZ::maj7"})
        assert (v.ok, v.error_type) == (False, "invalid_chord")
        assert "ZZ" in v.error and v.suggestion


# --- generate_song: an in-memory document -------------------------------------------

class TestGenerateSongDocument:
    def test_a_document_renders_without_a_file(self):
        r = api.generate_song({"title": "Doc", "tempo": 100,
                               "sections": [{"name": "A", "keys": "C::maj7, F::maj7"}]})
        assert r.mode == "song" and notes(r.midi)

    @pytest.mark.parametrize("doc", [{}, {"sections": []}, "not a song"])
    def test_a_document_needs_a_section(self, doc):
        with pytest.raises(GenerationError) as info:
            api.generate_song(doc)
        assert info.value.code == "ERR_SONG_001"

    @pytest.mark.parametrize("sections, error_type", [
        ([{"name": "A", "keys": "C::bogus"}], "invalid_recipe"),   # typed
        ([{"name": "A", "keys": "C", "satb": "broken"}], "invalid_song"),
        (["not a section"], "invalid_song"),
        ([{"name": "A", "keys": "C", "melody": "q9x"}], "invalid_syntax"),
    ])
    def test_failures_are_classified(self, sections, error_type):
        with pytest.raises(GenerationError) as info:
            api.generate_song({"sections": sections})
        assert info.value.error_type == error_type
