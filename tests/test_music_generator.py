"""music_generator, the CLI: where a take lands on disk (output paths, the
overwrite warning), the sidecar manifest written next to it, and the master
catalog of recent takes. Rendering is covered end to end by
test_integration.py; the shared builders by test_seam.py."""

import json
import re
from argparse import Namespace
from pathlib import Path

import pytest

import music_generator as mg


@pytest.fixture
def output(tmp_path, monkeypatch):
    """Point every output folder at tmp_path."""
    monkeypatch.setattr(mg, "OUTPUT_DIR", tmp_path)
    for name in ("AUDIO", "META", "MIDI"):
        monkeypatch.setattr(mg, f"{name}_DIR", tmp_path / name.lower())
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


def test_ensure_dirs_makes_the_output_folders(output):
    mg.ensure_dirs()
    assert sorted(p.name for p in output.iterdir()) == ["audio", "meta", "midi"]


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


# --- the sidecar manifest ---------------------------------------------------------

def test_write_manifest_records_the_args_and_the_companion_paths(output):
    midi = output / "midi" / "groove" / "take.mid"
    midi.parent.mkdir(parents=True)
    sidecar = mg.write_manifest(str(midi), Namespace(keys="C::maj7", bpm=90))
    assert sidecar == str(midi.parent / "take.args.json")
    data = json.loads(Path(sidecar).read_text())
    assert data["args"] == {"keys": "C::maj7", "bpm": 90}
    assert (data["midi"], data["audio"], data["metadata"]) == (
        str(midi), str(output / "audio" / "groove" / "take.wav"),
        str(output / "meta" / "groove" / "take.json"))
    assert data["file_catalog"]["base_name"] == "take"
    assert data["file_catalog"]["args_file"] == sidecar


def test_append_manifest_fields_merges(tmp_path):
    sidecar = tmp_path / "take.args.json"
    sidecar.write_text('{"a": 1}')
    mg.append_manifest_fields(str(sidecar), {"b": 2})
    mg.append_manifest_fields(str(sidecar), None)
    assert json.loads(sidecar.read_text()) == {"a": 1, "b": 2}


def test_append_manifest_fields_starts_over_from_an_unreadable_file(tmp_path):
    sidecar = tmp_path / "take.args.json"
    sidecar.write_text("{broken")
    mg.append_manifest_fields(str(sidecar), {"b": 2})
    assert json.loads(sidecar.read_text()) == {"b": 2}


# --- the master catalog -----------------------------------------------------------

def write_manifest(folder, base_name="song_a", keys="C::maj7, A::min9"):
    manifest = {
        "file_catalog": {"base_name": base_name},
        "generated_utc": "2026-07-02T00:00:00Z",
        "midi": f"output/midi/{base_name}/{base_name}.mid", "audio": "", "metadata": "",
        "args": {"keys": keys, "bpm": 120, "seconds": 60, "instrument": "piano",
                 "out": base_name},
    }
    path = folder / f"{base_name}.args.json"
    path.write_text(json.dumps(manifest))
    return str(path)


def catalog(folder):
    return json.loads((folder / "master_catalog.json").read_text())


class TestMasterCatalog:
    def test_takes_are_added_once(self, output):
        first = write_manifest(output, "song_a", keys="C::maj7")
        mg.update_master_catalog(first)
        (song,) = catalog(output)["songs"]
        assert (song["base_name"], song["keys"], song["bpm"]) == ("song_a", "C::maj7", 120)
        assert catalog(output)["last_updated"]

        mg.update_master_catalog(write_manifest(output, "song_b"))
        mg.update_master_catalog(first)   # already there: a no-op
        assert [s["base_name"] for s in catalog(output)["songs"]] == ["song_a", "song_b"]

    def test_only_the_last_100_takes_are_kept(self, output):
        for i in range(101):
            mg.update_master_catalog(write_manifest(output, f"song_{i}"))
        songs = catalog(output)["songs"]
        assert len(songs) == 100 and songs[0]["base_name"] == "song_1"

    def test_a_malformed_catalog_starts_over(self, output):
        (output / "master_catalog.json").write_text(json.dumps(["garbage"]))
        mg.update_master_catalog(write_manifest(output))
        assert [s["base_name"] for s in catalog(output)["songs"]] == ["song_a"]

    def test_an_unreadable_manifest_is_skipped(self, output):
        mg.update_master_catalog(str(output / "does_not_exist.json"))
        assert not (output / "master_catalog.json").exists()
