"""song_schema: the song file format. A setting that doesn't exist, or a value
it can't take, is an error that says where it is; an out-of-range number plays at
the nearest limit, with a warning. Neither is ever silent."""

import copy
import glob
import random
import re
from pathlib import Path

import pytest
import yaml

from musicgen import song_schema
from musicgen.arrangement import BASE_DEFAULTS, build_events, build_spec
from musicgen.errors import InvalidSongError
from musicgen.notes import MIX_CONTROLS
from musicgen.settings import SETTINGS, Text
from musicgen.song_schema import DEFAULTS, SECTION, SONG, check_song, from_song, to_song


def section(**settings):
    return {"sections": [{"name": "A", "keys": "C::maj7", **settings}]}


def problems(song):
    """What check_song says is wrong, one entry per problem."""
    try:
        check_song(song)
    except InvalidSongError as exc:
        return str(exc).splitlines()
    return []


class TestWhatIsWrong:
    @pytest.mark.parametrize("song, says", [
        (section(intrument="flute"), "Section 'A': intrument isn't a setting. Did you mean 'instrument'?"),
        (section(bass={"stlye": "root"}), "Section 'A': bass.stlye isn't a setting. Did you mean 'style'?"),
        (section(bass={"style": "wlaking"}), "Section 'A': bass.style: 'wlaking' isn't one of"),
        (section(satb="broken"), "Section 'A': satb: 'broken' isn't one of block, static"),
        (section(instrument="epaino"), "Section 'A': instrument: Unknown instrument 'epaino'. Did you mean 'epiano'?"),
        (section(voices={"tenr": "sax"}), "Section 'A': voices.tenr isn't a setting. Did you mean 'tenor'?"),
        (section(chords=["traids"]), "Section 'A': chords #1: 'traids' isn't one of"),
        (section(chords="triads"), "Section 'A': chords should be a list"),
        (section(chord_length="Z"), "Section 'A': chord_length: 'Z' isn't one of"),
        (section(mix={"sopranoo": {"vol": 3}}), "Section 'A': mix.sopranoo isn't a setting."),
        (section(perc={"interrupters": "qb,qc"}), "Section 'A': perc.interrupters should be a list"),
        (section(perc={"main_key": "funk:4/4:mde"}),
         "Section 'A': perc.main_key: 'funk:4/4:mde' isn't in the percussion library. Did you mean 'funk:4/4:med'?"),
        (section(perc={"interrupter_keys": ["fils:4/4:tomrim"]}),
         "Section 'A': perc.interrupter_keys #1: 'fils:4/4:tomrim' isn't in the percussion library."),
        (section(voicing="dens"), "Section 'A': voicing: 'dens' isn't one of satb, dense."),
        (section(perc={"fill_curve": 60}),  # an unquoted 1:0, as YAML reads it
         "Section 'A': perc.fill_curve should be text, not 60: put it in quotes."),
        (section(perc={"main": 5}), "Section 'A': perc.main should be text, not 5: put it in quotes."),
        (section(perc={"main_key": ["funk:4/4:med"]}),
         "Section 'A': perc.main_key should be text, not ['funk:4/4:med']."),
        ({"blocks": {"a": {"keys": "C"}}, "form": [{"a": "loud"}]},
         "Form entry 1 (a) should hold a section's settings, not 'loud'."),
        (section(perc={"pocket": {"c": "late"}}), "Section 'A': perc.pocket.c should be a number, not 'late'."),
        (section(tempo="fast"), "Section 'A': tempo should be a number, not 'fast'."),
        (section(tempo=True), "Section 'A': tempo should be a number, not True."),
        (section(beats=float("nan")), "Section 'A': beats should be a number, not nan."),
        (section(bass={"lock_kick": 1}), "Section 'A': bass.lock_kick should be true or false"),
        (section(bass="walking"), "Section 'A': bass should hold settings (style, step, lock_kick)"),
        (section(lead=True), "Section 'A': lead should hold settings"),
        (section(lead={"register": "top"}), "Section 'A': lead.register: 'top' isn't one of low, mid, high."),
        (section(key="H"), "Section 'A': key: Bad key 'H'"),
        (section(mode="lydain"), "Section 'A': mode: 'lydain' isn't one of"),
        (section(feel="funky"), "Section 'A': feel: 'funky' isn't one of"),
        (section(keys=["C", "F"]), "Section 'A': keys should be text"),
        (section(transition={"fill": "a bit"}), "Section 'A': transition.fill should be a length in beats"),
        (section(pan_spread=0.3),
         "Section 'A': pan_spread is set for the whole song: put it under 'defaults'."),
        ({**section(), "swing": 0.3}, "'swing' goes under 'defaults' (or in a section)."),
        ({**section(), "bmp": 90}, "bmp isn't a setting."),
        ({**section(), "defaults": {"swng": 0.3}}, "defaults.swng isn't a setting. Did you mean 'swing'?"),
        ({**section(), "defaults": ["swing"]}, "defaults should hold settings"),
        ({**section(), "length": {"minutes": 3}}, "length.minutes isn't a setting."),
        ({"sections": [{"keys": "C"}, {"keys": "C", "barz": 2}]}, "Section 2: barz isn't a setting."),
        # Lengths were once in bars of four beats; a song written then says how to write it now.
        (section(bars=2), "Section 'A': bars is gone: lengths are in beats. Write beats: 8."),
        ({"blocks": {"v": {"keys": "C", "bars": 2.5}}, "form": ["v"]},
         "Block 'v': bars is gone: lengths are in beats. Write beats: 10."),
        ({"blocks": {"v": {"keys": "C"}}, "form": [{"v": {"bars": "two"}}]},
         "Form entry 1 (v): bars is gone: lengths are in beats, four to each bar."),
        ({"blocks": {"v": {"keys": "C", "satb": "x"}}, "form": ["v"]}, "Block 'v': satb: 'x' isn't one of"),
        ({"blocks": {"v": "C"}, "form": ["v"]}, "Block 'v' should hold a section's settings"),
        ({"blocks": {"v": {"keys": "C"}}, "form": ["v", {"v": {"tmpo": 9}}]},
         "Form entry 2 (v): tmpo isn't a setting. Did you mean 'tempo'?"),
    ])
    def test_the_message_says_where_and_what(self, song, says):
        (problem,) = problems(song)
        assert problem.startswith(says)

    @pytest.mark.parametrize("song, says", [
        (section(keys="C::maj7, A::mni9"),
         "Section 'A': keys: Unknown chord recipe 'mni9' in token 'A::mni9'. Did you mean 'min9'?"),
        (section(keys="C, Q"), "Section 'A': keys: Bad key 'Q': a root is a note from A to G"),
        (section(melody="q1 q2 x3"), "Section 'A': melody: Bad melody token 'x3': a note is a length"),
        (section(lead={"motif": "q1 q9"}), "Section 'A': lead.motif: Bad melody token 'q9'"),
        (section(perc={"main": "qb,zz"}), "Section 'A': perc.main: Bad duration in token 'zz'"),
        (section(perc={"main": "qb,q!"}),
         "Section 'A': perc.main: Unknown drum letter '!' in token 'q!'. Letters here: abc"),
        (section(perc={"interrupters": ["sc,sc", "qx!"]}), "Section 'A': perc.interrupters #2: Unknown drum letter '!'"),
        (section(perc={"stages": ["8:qb,qc", "8:qb,zz"]}), "Section 'A': perc.stages #2: Bad duration in token 'zz'"),
        (section(perc={"stages": ["qb,qc"]}), "Section 'A': perc.stages #1: A percussion stage should be"),
        (section(perc={"main": "qb", "ghost_note": "!"}), "Section 'A': perc.ghost_note: Unknown drum letter '!'"),
        (section(perc={"main": "qb", "pocket": {"?": 0.03}}), "Section 'A': perc.pocket: Unknown drum letter '?'"),
        (section(perc={"main": "qb", "pocket": "c:0.03,?:0.02"}), "Section 'A': perc.pocket: Unknown drum letter '?'"),
        (section(chord_interrupters=["ec,ex"]), "Section 'A': chord_interrupters #1: Bad chord interrupter token 'ex'"),
        ({"blocks": {"v": {"keys": "C::mja7"}}, "form": ["v"]},
         "Block 'v': keys: Unknown chord recipe 'mja7' in token 'C::mja7'. Did you mean 'maj7'?"),
        ({**section(), "defaults": {"melody": "q1 zz"}}, "defaults.melody: Bad melody token 'zz'"),
    ])
    def test_a_typo_in_the_chords_melody_or_drums_says_where_and_what(self, song, says):
        (problem,) = problems(song)
        assert problem.startswith(says)

    def test_every_typo_is_listed_with_the_settings(self):
        song = {"sections": [
            {"name": "verse", "keys": "C::mja7", "melody": "x1", "satb": "x"},
            {"name": "solo", "keys": "C::maj7", "perc": {"main": "zz"}}]}
        assert [p.split(":")[0] for p in problems(song)] == [
            "Section 'verse'", "Section 'verse'", "Section 'verse'", "Section 'solo'"]

    def test_a_song_without_typos_passes(self):
        assert not problems(section(melody="q1 e#4' hr", perc={
            "main": "qb,eg,qc[vel+5],er", "interrupters": ["sc,sc,sc,sc"], "stages": ["8:qb,qc|sc,sc"],
            "ghost_note": "c", "pocket": {"c": 0.02}}, chord_interrupters=["ec,er"], keys="Am, C::maj7/E, [F, G]*2"))

    def test_every_problem_is_listed(self):
        found = problems({**section(satb="x", tempo="fast"), "defaults": {"nope": 1}})
        assert len(found) == 3

    def test_a_song_is_a_mapping(self):
        assert problems(["a", "list"]) == ["Song file must be a mapping at the top level."]

    def test_building_a_song_checks_it(self):
        with pytest.raises(InvalidSongError, match="Did you mean 'walking'"):
            build_spec(section(bass={"style": "wlaking"}))


class TestOutOfRange:
    """A number past its limit plays at the limit, with a warning."""

    @pytest.mark.parametrize("song, warning", [
        (section(tempo=5000), "Section 'A': tempo: 5000 is above the maximum, using 960."),
        (section(tempo=0), "Section 'A': tempo: 0 is below the minimum, using 20."),
        (section(tempo="5"), "Section 'A': tempo: 5 is below the minimum, using 20."),
        (section(beats=0), "Section 'A': beats: 0 is below the minimum, using 1."),
        (section(repeat=-1), "Section 'A': repeat: -1 is below the minimum, using 0.25."),
        # As many as a section can take is longer than a take: the song stops at the limit too.
        (section(repeat=1e9), ("Section 'A': repeat: 1e+09 is above the maximum, using 9999.",
                               "The song lasts 2500 seconds, above the maximum: it stops at 1800.")),
        (section(beats=1e9), ("Section 'A': beats: 1e+09 is above the maximum, using 40000.",
                              "The song lasts 20000 seconds, above the maximum: it stops at 1800.")),
        (section(beats=float("inf")), ("Section 'A': beats: inf is above the maximum, using 40000.",
                                       "The song lasts 20000 seconds, above the maximum: it stops at 1800.")),
        (section(bass={"style": "root", "step": 0}),
         "Section 'A': bass.step: 0 is below the minimum, using 0.0625."),
        (section(counterpoint={"step": 0}),
         "Section 'A': counterpoint.step: 0 is below the minimum, using 0.1."),
        (section(perc={"fill_rate": 15, "interrupters": ["qs,qs"]}),
         "Section 'A': perc.fill_rate: 15 is above the maximum, using 1."),
        (section(perc={"pocket": {"c": -0.1}}),
         "Section 'A': perc.pocket.c: -0.1 is below the minimum, using 0."),
        (section(perc={"pocket": "c:-0.1"}),
         "Section 'A': perc.pocket: -0.1 is below the minimum, using 0."),
        (section(perc={"fill_curve": "0:2"}),
         "Section 'A': perc.fill_curve: 2 is above the maximum, using 1."),
        (section(mix={"drums": {"vol": 200}}),
         "Section 'A': mix.drums.vol: 200 is above the maximum, using 127."),
        (section(lead={"density": 2}), "Section 'A': lead.density: 2 is above the maximum, using 1."),
        (section(instrument=300), "Section 'A': instrument: 300 is above the maximum, using 127."),
        (section(instrument="128"), "Section 'A': instrument: 128 is above the maximum, using 127."),
        (section(instrument=-1), "Section 'A': instrument: -1 is below the minimum, using 0."),
        (section(voices={"bass": 1000000}),
         "Section 'A': voices.bass: 1e+06 is above the maximum, using 127."),
        (section(lead={"instrument": "200"}),
         "Section 'A': lead.instrument: 200 is above the maximum, using 127."),
        (section(dynamics={"intensity": -1}),
         "Section 'A': dynamics.intensity: -1 is below the minimum, using 0."),
        (section(transition={"fill": "-8beats"}),
         "Section 'A': transition.fill: -8 is below the minimum, using 0."),
        ({**section(), "tempo": 1}, "tempo: 1 is below the minimum, using 20."),
        ({**section(), "length": {"seconds": 0}},
         "length.seconds: 0 is below the minimum, using 1."),
        (section(swing=5), "Section 'A': swing: 5 is above the maximum, using 0.75."),
        ({**section(), "defaults": {"swing": 5}},
         "defaults.swing: 5 is above the maximum, using 0.75."),
        ({"blocks": {"v": {"keys": "C", "beats": 0}}, "form": ["v"]},
         "Block 'v': beats: 0 is below the minimum, using 1."),
        ({"blocks": {"v": {"keys": "C"}}, "form": ["v", {"v": {"tempo": 1}}]},
         "Form entry 2 (v): tempo: 1 is below the minimum, using 20."),
    ])
    def test_it_warns_and_plays_at_the_limit(self, song, warning):
        warning, *cut = [warning] if isinstance(warning, str) else warning
        before = copy.deepcopy(song)
        checked, warnings = check_song(song)
        assert warnings == [warning]
        assert song == before  # the caller's document isn't touched
        assert check_song(checked) == (checked, [])  # nothing left to move
        spec = build_spec(song)
        assert spec.warnings == [warning, *cut]
        _events, beats = build_events(spec, rng=random.Random(1))
        assert beats > 0

    def test_a_quoted_number_is_a_number(self):
        checked, warnings = check_song(section(tempo="96", beats="10"))
        (sec,) = checked["sections"]
        assert (sec["tempo"], sec["beats"], warnings) == (96, 10, [])

    def test_speeding_up_a_song_keeps_its_sections_within_the_limits(self):
        song = {**section(tempo=200), "tempo": 100}
        assert build_spec(song, overrides={"tempo": 960}).sections[0]["tempo"] == 960
        assert build_spec(song, overrides={"tempo": 20}).sections[0]["tempo"] == 40


class TestTheSharedSettings:
    """Settings a song shares with the CLI and the rack come from one table."""

    def test_songs_and_grooves_have_the_same_defaults(self):
        # except the chord families a bare root draws from, and their order
        defaults = from_song(BASE_DEFAULTS)
        differ = {s.name for s in SETTINGS if s.song and defaults[s.name] != (
            s.default if s.default is not None or s.name in song_schema.NONE_BY_DEFAULT else
            "" if isinstance(s.kind, Text) else [])}
        assert differ == {"chords", "chords_order"}

    def test_every_place_is_in_the_format_once(self):
        places = [s.song for s in SETTINGS if s.song]
        assert len(set(places)) == len(places)
        assert {place.split(".")[0] for place in places} <= set(DEFAULTS)

    def test_there_and_back(self):
        values = {
            "bpm": 90, "instrument": "organ", "voice_instrument": ["bass=slapbass"],
            "bass_style": "walking", "bass_step": 1.0, "counterpoint_step": 0.25,
            "chords": ["ninths"], "perc_main": "qb", "perc_interrupters": ["qc"],
            "perc_pocket": "c:0.03", "swing": 0.3, "voicing": "dense",
            "chord_interrupters": ["ec,er"], "chord_fill_rate": 0.5,
            "perc_main_key": "funk:4/4:med", "perc_intr_keys": ["fills:4/4:tomrim"],
            "perc_stages": ["4:qb"], "perc_fill_curve": "0:1"}
        back = from_song(to_song(values))
        assert {name: back[name] for name in values} == values


class TestWhatIsFine:
    @pytest.mark.parametrize("settings", [
        # switched off or left empty, as YAML and the Song editor write them
        {"melody": None, "lead": None, "feel": None, "key": None, "mode": None},
        {"melody": "", "feel": "", "key": "", "mode": "", "lead": False},
        {"voices": None, "perc": None, "mix": None, "transition": None, "beats": None},
        {"perc": {"main": "", "pocket": None}, "transition": {"fill": False, "crash": False}},
        # the other spellings the engine takes
        {"instrument": 33, "voices": {"bass": "Electric Bass (finger)"}, "tempo": "96"},
        {"mode": "Dorian", "feel": "Funk", "key": "Am"},
        {"transition": {"fill": 6}}, {"transition": {"fill": "8beats"}},
        {"perc": {"main_key": None, "interrupter_keys": None, "stages": None, "fill_curve": ""}},
        {"perc": {"main_key": "funk:4/4:med", "stages": ["4:qb|qc"], "fill_curve": "0:1"}},
        {"voicing": "dense", "chord_interrupters": [], "chord_fill_rate": 0},
        {"perc": {"pocket": "c:0.03"}}, {"perc": {"pocket": {"c": 0.03}}},
    ])
    def test_accepted(self, settings):
        assert problems(section(**settings)) == []

    @pytest.mark.parametrize("path", sorted(glob.glob("songs/*.yml")))
    def test_every_shipped_song(self, path):
        assert problems(yaml.safe_load(Path(path).read_text())) == []

    def test_every_default_the_engine_falls_back_on(self):
        # A default the table doesn't know could never be set in a song.
        assert problems({**section(), "defaults": BASE_DEFAULTS}) == []
        assert set(BASE_DEFAULTS) <= set(DEFAULTS)


class TestTheDocs:
    def test_every_example_in_the_how_to_is_valid(self):
        text = Path("docs/how-to/create-an-arrangement.md").read_text()
        examples = [yaml.safe_load(block) for block in re.findall(r"```yaml\n(.*?)```", text, re.S)]
        assert len(examples) >= 10
        assert [p for song in examples for p in problems(song)] == []

    def test_the_reference_covers_every_setting(self):
        text = Path("docs/reference/song-format.md").read_text()
        named = set(re.findall(r"`([a-z_]+)`", text))
        nested = {"style", "step", "lock_kick", "main", "interrupters", "fill_rate", "ghost_rate",
                  "ghost_note", "pocket", "main_key", "interrupter_keys", "stages", "fill_curve", "suspension_prob", "anticipation_prob", "motif", "density",
                  "rests", "register", "intensity", "fill", "crash", "seconds",
                  *MIX_CONTROLS}
        assert (set(SONG) | set(DEFAULTS) | set(SECTION) | nested) - named == set()
