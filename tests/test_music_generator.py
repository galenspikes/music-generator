"""music_generator, the CLI: where a take lands on disk (output paths, the
overwrite warning), and the record of how it was made. Rendering is covered end to end by
test_integration.py; the shared builders by test_seam.py."""

import json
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

def test_ts_filename_is_the_stem_and_a_utc_timestamp():
    assert re.fullmatch(r"chord_\d{4}-\d{2}-\d{2}_\d{6}\.mid", mg.ts_filename("chord"))
    assert mg.ts_filename("").startswith("out_")


@pytest.mark.parametrize("out, folder", [
    ("my_song", "my_song"), (None, "fallback"), ("", "fallback"), ("out", "fallback")])
def test_resolve_out_path_files_takes_by_slug(output, out, folder):
    path = Path(mg.resolve_out_path(out, "fallback"))
    assert path.parent == output / "midi" / folder and path.parent.is_dir()
    assert path.name.startswith(f"{folder}_") and path.suffix == ".mid"


class TestWarnIfOverwriting:
    def test_a_fresh_path_is_quiet(self, tmp_path, capsys):
        assert mg.warn_if_overwriting(str(tmp_path / "fresh.mid")) is False
        assert capsys.readouterr().err == ""

    def test_an_existing_path_warns(self, tmp_path, capsys):
        target = tmp_path / "existing.mid"
        target.touch()
        assert mg.warn_if_overwriting(str(target)) is True
        assert "overwriting existing file" in capsys.readouterr().err

    def test_overwrite_acknowledges_it(self, tmp_path, capsys):
        target = tmp_path / "existing.mid"
        target.touch()
        assert mg.warn_if_overwriting(str(target), overwrite_ok=True) is True
        assert capsys.readouterr().err == ""


# --- a take and its record ----------------------------------------------------------

@pytest.fixture
def run(output, monkeypatch):
    """Run the CLI; returns (the take's MIDI bytes, its record)."""
    def run(*argv):
        shutil.rmtree(mg.MIDI_DIR, ignore_errors=True)
        monkeypatch.setattr(mg.sys, "argv", ["music_generator.py", *argv, "--no-play"])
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
    assert record["args"] == {"song": "tests/songs/tune.yml", "bpm": 90, "seed": 3, "no_play": True}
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
    ("--perc-stages", "zz"), ("--perc-fill-curve", "zz"), ("--perc-pocket", "zz"),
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
    song.write_text("sections: [{name: a, keys: C, bars: 1}]")
    for piece in (("--song", str(song)), ("--keys", "C", "--seconds", "2")):
        plain, _ = run(*piece, "--seed", "1")
        drums, _ = run(*piece, "--seed", "1", "--perc-lib", str(library), "--perc-main-key", "mine")
        assert len(drums) > len(plain)


def test_a_take_that_fails_leaves_nothing_behind(run, output):
    with pytest.raises(SystemExit):
        run("--keys", "C::nope")
    assert not list(output.rglob("*.*"))
