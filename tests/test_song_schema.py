"""song_schema: the song file format. A setting that doesn't exist, or a value
it can't take, is an error that says where it is — never silently ignored."""

import glob
import re
from pathlib import Path

import pytest
import yaml

from musicgen import song_schema
from musicgen.arrangement import BASE_DEFAULTS, build_spec
from musicgen.errors import InvalidSongError
from musicgen.song_schema import DEFAULTS, SECTION, SONG, check_song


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
        (section(mix={"drums": {"vol": 200}}), "Section 'A': mix.drums.vol should be a number from 0 to 127"),
        (section(perc={"fill_rate": 15}), "Section 'A': perc.fill_rate should be a number from 0 to 1, not 15."),
        (section(perc={"interrupters": "qb,qc"}), "Section 'A': perc.interrupters should be a list"),
        (section(perc={"pocket": {"c": -0.1}}), "Section 'A': perc.pocket.c should be a number, 0 or more"),
        (section(tempo="fast"), "Section 'A': tempo should be a number above 0, not 'fast'."),
        (section(tempo=True), "Section 'A': tempo should be a number above 0, not True."),
        (section(bars=float("nan")), "Section 'A': bars should be a number above 0"),
        (section(bass={"lock_kick": 1}), "Section 'A': bass.lock_kick should be true or false"),
        (section(bass="walking"), "Section 'A': bass should hold settings (style, step, lock_kick)"),
        (section(lead=True), "Section 'A': lead should hold settings"),
        (section(lead={"register": "top"}), "Section 'A': lead.register: 'top' isn't one of low, mid, high."),
        (section(key="H"), "Section 'A': key: Bad key 'H'"),
        (section(mode="lydain"), "Section 'A': mode: 'lydain' isn't one of"),
        (section(feel="funky"), "Section 'A': feel: 'funky' isn't one of"),
        (section(keys=["C", "F"]), "Section 'A': keys should be text"),
        (section(transition={"fill": "a bit"}), "Section 'A': transition.fill should be a length in bars"),
        (section(swing=0.3), "Section 'A': swing is set for the whole song: put it under 'defaults'."),
        ({**section(), "swing": 0.3}, "'swing' goes under 'defaults' (or in a section)."),
        ({**section(), "bmp": 90}, "bmp isn't a setting."),
        ({**section(), "defaults": {"swng": 0.3}}, "defaults.swng isn't a setting. Did you mean 'swing'?"),
        ({**section(), "defaults": ["swing"]}, "defaults should hold settings"),
        ({**section(), "length": {"minutes": 3}}, "length.minutes isn't a setting."),
        ({"sections": [{"keys": "C"}, {"keys": "C", "barz": 2}]}, "Section 2: barz isn't a setting."),
        ({"blocks": {"v": {"keys": "C", "satb": "x"}}, "form": ["v"]}, "Block 'v': satb: 'x' isn't one of"),
        ({"blocks": {"v": "C"}, "form": ["v"]}, "Block 'v' should hold a section's settings"),
        ({"blocks": {"v": {"keys": "C"}}, "form": ["v", {"v": {"tmpo": 9}}]},
         "Form entry 2 (v): tmpo isn't a setting. Did you mean 'tempo'?"),
    ])
    def test_the_message_says_where_and_what(self, song, says):
        (problem,) = problems(song)
        assert problem.startswith(says)

    def test_every_problem_is_listed(self):
        found = problems({**section(satb="x", tempo=0), "defaults": {"nope": 1}})
        assert len(found) == 3

    def test_a_song_is_a_mapping(self):
        assert problems(["a", "list"]) == ["Song file must be a mapping at the top level."]

    def test_building_a_song_checks_it(self):
        with pytest.raises(InvalidSongError, match="Did you mean 'walking'"):
            build_spec(section(bass={"style": "wlaking"}))


class TestWhatIsFine:
    @pytest.mark.parametrize("settings", [
        # switched off or left empty, as YAML and the Song editor write them
        {"melody": None, "lead": None, "feel": None, "key": None, "mode": None},
        {"melody": "", "feel": "", "key": "", "mode": "", "lead": False},
        {"voices": None, "perc": None, "mix": None, "transition": None, "bars": None},
        {"perc": {"main": "", "pocket": None}, "transition": {"fill": False, "crash": False}},
        # the other spellings the engine takes
        {"instrument": 33, "voices": {"bass": "Electric Bass (finger)"}, "tempo": "96"},
        {"mode": "Dorian", "feel": "Funk", "key": "Am"},
        {"transition": {"fill": 1.5}}, {"transition": {"fill": "2bars"}},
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
                  "ghost_note", "pocket", "suspension_prob", "anticipation_prob", "motif", "density",
                  "rests", "register", "intensity", "fill", "crash", "seconds",
                  *song_schema.MIX_CONTROLS}
        assert (set(SONG) | set(DEFAULTS) | set(SECTION) | nested) - named == set()
