"""Songs rendered from the command line.

Every song in ``songs/`` renders, and ``--song`` honours a song's own tempo and
length: the flags' defaults (``--bpm 120``, ``--chord-length e``, ...) must not
take their place, while an *explicit* ``--bpm`` still rescales it all.
"""

import sys
from pathlib import Path

import mido
import pytest

import music_generator as mg
from musicgen import arrangement as arr
from musicgen.events import Note

REPO = Path(__file__).resolve().parent.parent
TUNE = REPO / "tests" / "songs" / "tune.yml"
SONG_FILES = [TUNE, *sorted((REPO / "songs").glob("*.yml"))]


@pytest.fixture
def render(tmp_path, monkeypatch):
    """Run the command and load the MIDI it writes."""
    monkeypatch.setattr(mg, "MIDI_DIR", tmp_path)

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["music_generator.py", *map(str, argv), "--no-play"])
        mg.main()
        (file,) = tmp_path.rglob("*.mid")
        return mido.MidiFile(file)
    return run


def _tempos(mid):
    return {round(60_000_000 / m.tempo)
            for tr in mid.tracks for m in tr if m.type == "set_tempo"}


@pytest.mark.parametrize("song", SONG_FILES, ids=lambda p: p.stem)
def test_song_renders(song, render):
    mid = render("--song", song)
    assert mid.length > 0
    assert any(m.type == "note_on" and m.velocity > 0 for tr in mid.tracks for m in tr)


def test_song_honors_yaml_tempo_and_length(render):
    # The song path once forced 120 bpm and eighth-note chords on every song,
    # which made them four times too short.
    mid = render("--song", TUNE)
    assert _tempos(mid) == {140, 148}
    beats = 2 * 4 * 2, 4 * 4 * 2  # repeats x chords x a half note
    assert mid.length == pytest.approx(beats[0] * 60 / 140 + beats[1] * 60 / 148, abs=0.5)


def test_cli_bpm_override_still_scales(render):
    assert max(_tempos(render("--song", TUNE, "--bpm", "90"))) <= 100


@pytest.mark.parametrize("song", [p for p in SONG_FILES if "melody:" in p.read_text(encoding="utf-8")],
                         ids=lambda p: p.stem)
def test_song_melody_is_monophonic(song):
    # A song that declares a melody must play it as a single soprano line — if
    # the SATB soprano weren't suppressed, melody + arpeggio would overlap.
    events, _ = arr.build_events(arr.load_spec(str(song)))
    sop = sorted((e.when, e.dur) for e in events
                 if isinstance(e, Note) and e.voice == "soprano")
    assert all(sop[i][0] >= sop[i - 1][0] + sop[i - 1][1] - 1e-6
               for i in range(1, len(sop))), \
        f"{song.stem}: soprano not monophonic (melody doubled with SATB?)"
