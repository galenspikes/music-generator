"""music_generator, the CLI: where a take lands on disk (every take keeps its own
file), and the record of how it was made. Rendering is covered end to end by
test_integration.py; the shared builders by test_seam.py."""

import json
import sys
import re
import shutil
from pathlib import Path

import pytest

import music_generator as mg


@pytest.fixture
def output(tmp_path, monkeypatch):
    """Write takes under tmp_path."""
    monkeypatch.setattr(mg, "MIDI_DIR", tmp_path / "midi")
    return tmp_path


# --- output paths -----------------------------------------------------------------

def test_a_take_is_named_after_out_and_the_time(output):
    take = Path(mg.new_take("chord", "fallback"))
    assert take.parent == output / "midi" / "chord" and take.is_file()
    assert re.fullmatch(r"chord_\d{4}-\d{2}-\d{2}_\d{6}\.mid", take.name)


@pytest.mark.parametrize("out, folder", [
    ("my_song", "my_song"), (None, "fallback"), ("", "fallback"), ("out", "fallback")])
def test_takes_are_filed_by_name(output, out, folder):
    take = Path(mg.new_take(out, "fallback"))
    assert take.parent == output / "midi" / folder and take.name.startswith(f"{folder}_")


def test_takes_made_in_the_same_second_are_all_kept(output, monkeypatch):
    monkeypatch.setattr(mg, "_now", lambda: "2026-12-20_141503")
    takes = [Path(mg.new_take("same", "fallback")).name for _ in range(4)]
    assert takes == ["same_2026-12-20_141503.mid", "same_2026-12-20_141503_2.mid",
                     "same_2026-12-20_141503_3.mid", "same_2026-12-20_141503_4.mid"]


@pytest.mark.parametrize("out", ["a/b", "../up", "back\\slash", ".."])
def test_out_is_a_name_not_a_path(output, monkeypatch, capsys, out):
    monkeypatch.setattr(sys, "argv", ["music_generator.py", "--keys", "C", "--seconds", "1",
                                         "--out", out])
    with pytest.raises(SystemExit) as stop:
        mg.main()
    assert stop.value.code == 2
    assert f"--out takes a name, not a path: {out!r}" in capsys.readouterr().err
    assert not (output / "midi").exists()


# --- a take and its record ----------------------------------------------------------

@pytest.fixture
def run(output, monkeypatch):
    """Run the CLI; returns (the take's MIDI bytes, its record)."""
    def run(*argv):
        shutil.rmtree(mg.MIDI_DIR, ignore_errors=True)
        monkeypatch.setattr(sys, "argv", ["music_generator.py", *argv])
        mg.main()
        midi, = (p for p in mg.MIDI_DIR.rglob("*.mid") if not p.stem.endswith("_bass"))
        record, = mg.MIDI_DIR.rglob("*.args.json")
        assert record.name == midi.stem + ".args.json"
        return midi.read_bytes(), json.loads(record.read_text())
    return run


GROOVE = ("--keys", "C, Am", "--seconds", "4", "--chords-order", "random",
          "--perc-main", "qb,qc", "--perc-ghost-rate", "0.5")
SONG = ("--song", "tests/songs/tune.yml")


def test_a_groove_records_every_setting(run):
    _, record = run(*GROOVE, "--bpm", "90", "--seed", "3")
    args = record["args"]
    assert (args["keys"], args["bpm"], args["seed"], args["swing"]) == ("C, Am", 90, 3, 0.0)
    assert Path(record["midi"]).name.startswith("out_") and record["generated_utc"]


def test_a_song_records_what_was_set_on_top_of_it(run):
    _, record = run(*SONG, "--bpm", "90", "--seed", "3")
    assert record["args"] == {"song": "tests/songs/tune.yml", "bpm": 90, "seed": 3}
    assert Path(record["midi"]).name.startswith("tune_")


@pytest.mark.parametrize("argv", [GROOVE, SONG])
def test_a_take_without_a_seed_can_be_played_again(run, argv, caplog):
    caplog.set_level("INFO")
    take, record = run(*argv)
    seed = record["args"]["seed"]
    assert f"--seed {seed} plays this take again" in caplog.text
    assert run(*argv, "--seed", str(seed))[0] == take
    assert run(*argv, "--seed", str(seed + 1))[0] != take


@pytest.mark.parametrize("song, message", [
    (None, "Can't read the song {path}: No such file or directory."),
    (b"a: [1,\nb: }", "The song {path} isn't valid YAML: line 2, column 4: "
                      "expected the node content, but found '}}'."),
    (b"\xff\xfe\x00\x81", "The song {path} isn't a text file."),
])
def test_an_unreadable_song_is_one_line_saying_why(run, tmp_path, capsys, song, message):
    path = tmp_path / "song.yml"
    if song is not None:
        path.write_bytes(song)
    with pytest.raises(SystemExit) as exit_info:
        run("--song", str(path))
    assert exit_info.value.code == 2
    assert capsys.readouterr().err == f"music_generator.py: error: {message.format(path=path)}\n"


@pytest.mark.parametrize("setting", [
    ("--perc-main", "qb[loud]"), ("--perc-interrupters", "qb["), ("--chord-interrupters", "zz"),
    ("--perc-stages", "zz"), ("--perc-fill-rate", "zz"), ("--perc-fill-rate", "0.1:zz"), ("--perc-pocket", "zz"),
    ("--perc-main-key", "zz"), ("--perc-interrupter-keys", "zz"), ("--perc-lib", "zz")])
def test_a_setting_that_cannot_be_read_is_one_line_naming_it(run, capsys, setting):
    with pytest.raises(SystemExit) as exit_info:
        run("--keys", "C", "--seconds", "2", *setting)
    err = capsys.readouterr().err
    assert exit_info.value.code == 2
    assert err.startswith("music_generator.py: error: ") and err.count("\n") == 1
    assert setting[1] in err or "'loud'" in err


def test_a_song_and_a_groove_use_the_same_percussion_library(run, tmp_path):
    library, song = tmp_path / "mine.json", tmp_path / "song.yml"
    library.write_text('{"groups": {"mine": {"main": ["qb,qc"]}}}')
    song.write_text("sections: [{name: a, keys: C, beats: 4}]")
    for piece in (("--song", str(song)), ("--keys", "C", "--seconds", "2")):
        plain, _ = run(*piece, "--seed", "1")
        drums, _ = run(*piece, "--seed", "1", "--perc-lib", str(library), "--perc-main-key", "mine")
        assert len(drums) > len(plain)


def test_stems_print_every_file_written_once(output, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["music_generator.py", "--keys", "C", "--seconds", "2",
                                      "--stems", "--out", "stems"])
    mg.main()
    written = sorted(str(p) for p in mg.MIDI_DIR.rglob("*.mid"))
    printed = [line.removeprefix("Wrote ") for line in capsys.readouterr().out.splitlines()
               if line.startswith("Wrote ")]
    assert len(written) > 1 and sorted(printed) == written


def test_a_take_that_fails_leaves_nothing_behind(run, output):
    with pytest.raises(SystemExit):
        run("--keys", "C::nope")
    assert not list(output.rglob("*.*"))


# --- settings that change nothing say so -------------------------------------------

@pytest.mark.parametrize("argv, warning", [
    # named as typed
    ((*SONG, "--keys", "C, F"), "--keys does nothing with a song: the song file says what to play."),
    ((*SONG, "--seconds", "30"), "--seconds does nothing with a song: the song file says what to play."),
    (("--keys", "C", "--seconds", "2", "--bass-step", "0.25"),
     "--bass-step does nothing while the bass style is follow."),
    (("--keys", "C", "--seconds", "2", "--mix", "bass.vol=90", "--no-split-stems"),
     "--mix bass does nothing while separate tracks is off."),
])
def test_a_setting_that_changes_nothing_says_so(run, caplog, argv, warning):
    run(*argv)
    assert f"WARNING: {warning}" in caplog.text


@pytest.mark.parametrize("argv", [(*SONG, "--bpm", "90"), GROOVE])
def test_settings_that_apply_say_nothing(run, caplog, argv):
    run(*argv)
    assert "does nothing" not in caplog.text


# --- a huge length is moved to the limit ------------------------------------------

def test_a_length_past_the_limit_is_moved_to_it(run, caplog):
    run("--keys", "C", "--seconds", "6000")
    assert "WARNING: seconds: 6000 is above the maximum, using 5400." in caplog.text


@pytest.mark.parametrize("flag, value, warning", [
    ("--instrument", "300", "instrument: 300 is above the maximum, using 127."),
    ("--instrument", "-1", "instrument: -1 is below the minimum, using 0."),
    ("--voice-instrument", "bass=500", "voice_instrument: 500 is above the maximum, using 127."),
])
def test_an_instrument_number_past_the_last_program_is_moved_to_it(run, caplog, flag, value, warning):
    run("--keys", "C", "--seconds", "2", flag, value)
    assert f"WARNING: {warning}" in caplog.text


def test_a_full_progression_past_the_limit_is_cut_there(run, caplog):
    # 1500 whole-note chords at 60 bpm: one pass is 6000 seconds.
    run("--keys", "C::maj7*1500", "--full-progression", "--chord-len", "w", "--bpm", "60")
    assert "WARNING: seconds: 6000 is above the maximum, using 5400." in caplog.text


# --- a misspelling is one line that suggests the nearest ----------------------------

@pytest.mark.parametrize("argv, message", [
    (("--bass-style", "walkng"), "argument --bass-style: 'walkng' isn't one of follow, none, "
     "root, octaves, fifths, walking, arp. Did you mean 'walking'?"),
    (("--chords", "triads", "sevnths"), "argument --chords: 'sevnths' isn't one of "
     "chromatic-mediants, extended-chords, triads, sevenths, ninths, quartal, sus, add6, "
     "lyd-dom. Did you mean 'sevenths'?"),
    (("--chord-length", "x"), "argument --chord-length: 'x' isn't one of w, h, q, e, s, t."),
    (("--bas-style", "walking"), "there's no --bas-style. Did you mean '--bass-style'?"),
    (("--keys", "C", "F"), "unrecognized arguments: F"),
    (("--bpm", "fast"), "argument --bpm: invalid int value: 'fast'"),
])
def test_a_misspelling_is_one_line_suggesting_the_nearest(run, capsys, argv, message):
    with pytest.raises(SystemExit) as exit_info:
        run(*argv)
    assert exit_info.value.code == 2
    assert capsys.readouterr().err == f"music_generator.py: error: {message}\n"
