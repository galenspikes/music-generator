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
SONG = ("--song", "songs/kiss.yml")


def test_a_groove_records_every_setting(run):
    _, record = run(*GROOVE, "--bpm", "90", "--seed", "3")
    args = record["args"]
    assert (args["keys"], args["bpm"], args["seed"], args["swing"]) == ("C, Am", 90, 3, 0.0)
    assert Path(record["midi"]).name.startswith("out_") and record["generated_utc"]


def test_a_song_records_what_was_set_on_top_of_it(run):
    _, record = run(*SONG, "--bpm", "90", "--seed", "3")
    assert record["args"] == {"song": "songs/kiss.yml", "bpm": 90, "seed": 3, "no_play": True}
    assert Path(record["midi"]).name.startswith("kiss_")


@pytest.mark.parametrize("argv", [GROOVE, SONG])
def test_a_take_without_a_seed_can_be_played_again(run, argv, caplog):
    caplog.set_level("INFO")
    take, record = run(*argv)
    seed = record["args"]["seed"]
    assert f"--seed {seed} plays this take again" in caplog.text
    assert run(*argv, "--seed", str(seed))[0] == take
    assert run(*argv, "--seed", str(seed + 1))[0] != take


def test_a_take_that_fails_leaves_nothing_behind(run, output):
    with pytest.raises(SystemExit):
        run("--keys", "C::nope")
    assert not list(output.rglob("*.*"))
