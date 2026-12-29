"""The mix: each part's volume, pan, reverb and chorus, from the rack, the command
line and song files alike, and where each part starts when nothing sets it."""

import io
import shutil
import subprocess
import sys

import mido
import pytest
import yaml

import music_generator
from musicgen.errors import SpecError
from musicgen.midiout import starting_mix
from musicgen.notes import DRUM_CH, LEAD_CH, MIX_PARTS
from musicgen.params import build_parser
from musicgen.settings import idle_reasons, mix_entries, mix_of
from musicgen.song_schema import from_song, to_song
from musicgen.web import generator_api as api
from musicgen.web.param_schema import song_values

CHANNELS = {"soprano": 0, "alto": 1, "tenor": 2, "bass": 3, "lead": LEAD_CH, "drums": DRUM_CH}
SENDS = {"vol": 7, "pan": 10, "reverb": 91, "chorus": 93}


def controls(midi: bytes, part: str, send: str) -> list[int]:
    """The values a part's channel is sent for one send, in order."""
    file = mido.MidiFile(file=io.BytesIO(midi))
    return [m.value for track in file.tracks for m in track
            if m.type == "control_change" and m.channel == CHANNELS[part]
            and m.control == SENDS[send]]


def every_send(midi: bytes) -> dict:
    return {(part, send): controls(midi, part, send) for part in CHANNELS for send in SENDS}


# --- reading it ---------------------------------------------------------------------

def test_entries_become_a_song_mix_and_back():
    mix, warnings = mix_of(["drums.vol=66", "Soprano.pan = 90", "drums.reverb=40.4"])
    assert (mix, warnings) == ({"drums": {"vol": 66, "reverb": 40}, "soprano": {"pan": 90}}, [])
    assert mix_entries(mix) == ["drums.vol=66", "drums.reverb=40", "soprano.pan=90"]
    assert mix_of(["drums.vol=10", "drums.vol=20"])[0] == {"drums": {"vol": 20}}  # the later wins


def test_a_value_past_the_ends_plays_at_the_end_and_says_so():
    mix, warnings = mix_of(["bass.vol=200", "bass.pan=-5"])
    assert mix == {"bass": {"vol": 127, "pan": 0}}
    assert warnings == ["mix bass.vol: 200 is above the maximum, using 127.",
                        "mix bass.pan: -5 is below the minimum, using 0."]


@pytest.mark.parametrize("entry, says", [
    ("drum.vol=66", "'drum' isn't one of soprano, alto, tenor, bass, lead, drums. Did you mean 'drums'?"),
    ("drums.volume=66", "Did you mean 'vol'?"),
    ("drums=66", "PART.SEND=VALUE"),
    ("drums.vol", "PART.SEND=VALUE"),
    ("drums.vol=loud", "should be a number from 0 to 127, not 'loud'"),
])
def test_an_entry_it_cant_read_says_what_is_wrong(entry, says):
    with pytest.raises(SpecError, match=says.replace("(", r"\(").replace("?", r"\?")):
        mix_of([entry])


def test_a_song_states_its_mix_as_the_rack_holds_it():
    assert to_song({"mix": ["drums.vol=66"]}) == {"mix": {"drums": {"vol": 66}}}
    assert from_song({"mix": {"drums": {"vol": 66}}})["mix"] == ["drums.vol=66"]
    assert song_values({"sections": [{"keys": "C"}]})["mix"] == []


# --- where each part starts ---------------------------------------------------------

def test_every_part_starts_where_the_take_puts_it():
    """The starting values the instrument shows in grey are the ones every take sends:
    the volumes, Width's pans, and no reverb or chorus sent at all."""
    for spread in (0.0, 0.5, 1.0):
        sent = every_send(api.generate({"seconds": 4, "lead": True, "pan_spread": spread,
                                        "perc_main": "qb, qc"}).midi)
        start = starting_mix(spread)
        for part in CHANNELS:
            assert sent[(part, "vol")] == [start[part]["vol"]]
            assert sent[(part, "pan")] == ([] if spread == 0 or part == "drums"
                                           else [start[part]["pan"]])  # the lead centred
            assert start[part]["reverb"] == start[part]["chorus"] == 0
            assert sent[(part, "reverb")] == sent[(part, "chorus")] == []
    assert starting_mix(1.0)["soprano"]["pan"] == 127 and starting_mix(1.0)["bass"]["pan"] == 1
    assert set(starting_mix()) == set(MIX_PARTS)


# --- what it plays ------------------------------------------------------------------

def test_without_a_mix_nothing_more_is_sent():
    """Nothing set, nothing new in the MIDI: a take is what it was before the mix."""
    spec = {"seconds": 4, "perc_main": "qb, qc", "seed": 3}
    assert api.generate(spec).midi == api.generate({**spec, "mix": []}).midi


def test_a_groove_sends_each_part_its_mix_after_where_it_starts():
    r = api.generate({"seconds": 4, "perc_main": "qb, qc", "lead": True,
                      "mix": ["drums.vol=66", "soprano.pan=90", "bass.reverb=70",
                              "lead.chorus=30", "alto.vol=127"]})
    assert controls(r.midi, "drums", "vol") == [118, 66]
    assert controls(r.midi, "soprano", "pan") == [90]
    assert controls(r.midi, "bass", "reverb") == [70]
    assert controls(r.midi, "lead", "chorus") == [30]
    assert controls(r.midi, "alto", "vol") == [96, 127]
    assert r.warnings == []


def test_the_racks_mix_is_the_songs_whole_mix_under_each_sections_own():
    song = yaml.safe_dump({
        "tempo": 120, "defaults": {"mix": {"drums": {"vol": 80}, "soprano": {"pan": 20}},
                                   "perc": {"main": "qb, qc"}},
        "sections": [{"name": "a", "keys": "C::maj7", "beats": 4},
                     {"name": "b", "keys": "F::maj7", "beats": 4, "mix": {"drums": {"vol": 66}}}]})
    rack = {**song_values(yaml.safe_load(song)), "song_yaml": song, "seed": 1}
    assert rack["mix"] == ["drums.vol=80", "soprano.pan=20"]
    own = api.generate(rack).midi
    assert controls(own, "drums", "vol") == [118, 80, 66]
    assert controls(own, "soprano", "pan") == [20, 20]
    # Changed on the rack, the song-wide mix is the rack's, whole: what it leaves out is gone.
    turned = api.generate({**rack, "mix": ["drums.vol=100"]}).midi
    assert controls(turned, "drums", "vol") == [118, 100, 66]
    assert controls(turned, "soprano", "pan") == []
    assert controls(api.generate({**rack, "mix": []}).midi, "drums", "vol") == [118, 66]


# --- what can't sound ---------------------------------------------------------------

def args(*flags):
    return build_parser().parse_args(list(flags))


def test_each_part_says_why_it_cant_sound():
    reasons = idle_reasons(args("--no-split-stems", "--lead"))
    assert {part: reasons.get(f"mix.{part}") for part in MIX_PARTS} == {
        **{voice: "does nothing while separate tracks is off"
           for voice in ("soprano", "alto", "tenor", "bass", "lead")}, "drums": None}
    assert idle_reasons(args())["mix.lead"] == "does nothing while the lead is off"
    assert not any(key.startswith("mix.") and key != "mix.lead" for key in idle_reasons(args()))


@pytest.fixture
def take():
    name = "_itest_mix"
    yield name
    shutil.rmtree(music_generator.MIDI_DIR / name, ignore_errors=True)


def test_the_command_line_takes_it_and_warns_about_a_part_that_cant_sound(take):
    out = subprocess.run(
        [sys.executable, "music_generator.py", "--keys", "C::maj7", "--seconds", "2",
         "--mix", "drums.vol=66", "--mix", "lead.vol=300", "--out", take],
        capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "mix lead.vol: 300 is above the maximum, using 127." in out.stderr + out.stdout
    assert "mix lead does nothing while the lead is off." in out.stderr + out.stdout
    bad = subprocess.run([sys.executable, "music_generator.py", "--mix", "drum.vol=66"],
                         capture_output=True, text=True)
    assert bad.returncode == 2 and "Did you mean 'drums'?" in bad.stderr
