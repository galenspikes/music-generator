"""render.py, the ``play_music`` wrapper: generate MIDI, then render it to
audio with FluidSynth and post-process it with ffmpeg.

The command builders and helpers are pure. The pipeline (post_process, main)
runs here against a recording stand-in for subprocess.run, so no audio tools
are needed; run_generator runs the real generator."""

import json
import shutil
from pathlib import Path

import pytest

import music_generator as mg
import render


# --- FX presets and command builders ----------------------------------------------

@pytest.mark.parametrize("preset, expected", [
    ("none", []),
    ("dry", ["-o", "synth.chorus.active=0", "-o", "synth.reverb.active=0"]),
])
def test_fx_presets(preset, expected):
    assert render.fx_opts(preset, have_sf2=True) == expected


@pytest.mark.parametrize("preset, settings", [
    ("chorus-super", {"synth.chorus.active=1", "synth.chorus.nr=5"}),
    ("lush", {"synth.chorus.active=1", "synth.reverb.active=1"}),
])
def test_wet_presets_turn_effects_on(preset, settings):
    opts = render.fx_opts(preset, have_sf2=True)
    assert opts[::2] == ["-o"] * (len(opts) // 2)   # every setting is an -o pair
    assert settings <= set(opts[1::2])


def test_fx_opts_are_a_copy():
    render.fx_opts("dry", True).append("x")
    assert render.FX_PRESETS["dry"][-1] != "x"


def test_no_soundfont_means_no_fx():
    assert render.fx_opts("lush", have_sf2=False) == []


def test_an_unknown_preset_exits_naming_the_choices():
    with pytest.raises(SystemExit, match="Choices: none, dry, chorus-super, lush"):
        render.fx_opts("bogus", True)


def test_fluidsynth_render_cmd():
    assert render.fluidsynth_render_cmd("fs", ["-o", "x"], "a.wav", "s.sf2", "m.mid") == [
        "fs", "-q", "-ni", "-o", "x", "-F", "a.wav", "s.sf2", "m.mid"]


def test_ffmpeg_loudnorm_cmd():
    assert render.ffmpeg_loudnorm_cmd("ff", "i.wav", "o.wav") == [
        "ff", "-y", "-hide_banner", "-loglevel", "error", "-i", "i.wav",
        "-af", "loudnorm=I=-14:TP=-1.0:LRA=11", "-ar", "44100", "o.wav"]


@pytest.mark.parametrize("db", ["2", "-6"])
def test_ffmpeg_volume_cmd(db):
    assert render.ffmpeg_volume_cmd("ff", "i.wav", "o.wav", db) == [
        "ff", "-y", "-hide_banner", "-loglevel", "error", "-i", "i.wav",
        "-af", f"volume={db}dB", "o.wav"]


# --- config and tools -----------------------------------------------------------------

def test_load_config(tmp_path):
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text('{"default_sf2": "a.sf2"}')
    bad.write_text("{invalid")
    assert render.load_config(good) == {"default_sf2": "a.sf2"}
    assert render.load_config(bad) == {}
    assert render.load_config(tmp_path / "missing.json") == {}


@pytest.mark.parametrize("flags, expected", [
    ([["--output-dir", "output/audio"]], "output/audio"),
    ([["--sf2", "a.sf2"], ["--output-dir", "/custom"], "--normalize"], "/custom"),
    ([["--output-dir"]], None),         # no value
    (["--output-dir"], None),
    ([], None),
])
def test_config_output_dir(flags, expected):
    assert render._config_output_dir({"default_wrapper_flags": flags}) == expected
    assert render._config_output_dir({}) is None


def test_find_tool_falls_back_to_path(monkeypatch):
    monkeypatch.setattr(render.shutil, "which", lambda name: f"/on/path/{name}")
    assert render.find_tool("definitely-not-installed-xyz") == \
        "/on/path/definitely-not-installed-xyz"
    monkeypatch.setattr(render.shutil, "which", lambda name: None)
    assert render.find_tool("definitely-not-installed-xyz") is None


# --- soundfonts -----------------------------------------------------------------------

def test_list_soundfonts(tmp_path):
    assert render.list_soundfonts(tmp_path / "nope") == []
    for name in ("zeta.sf2", "alpha.sf2", "alpha.sf3", "notes.txt"):
        (tmp_path / name).touch()
    assert render.list_soundfonts(tmp_path) == ["alpha.sf2", "zeta.sf2"]


@pytest.mark.parametrize("value", [None, "", "has/a/slash.sf2", "back\\slash.sf2",
                                   "not-there"])
def test_resolve_sf2_passes_through_what_it_cannot_resolve(tmp_path, value):
    assert render.resolve_sf2(value, tmp_path) == value


def test_resolve_sf2_finds_a_bare_name_in_the_soundfonts_folder(tmp_path):
    (tmp_path / "arachno.sf2").touch()
    for value in ("arachno", "arachno.sf2"):
        assert render.resolve_sf2(value, tmp_path) == str(tmp_path / "arachno.sf2")


def test_resolve_sf2_keeps_a_real_path(tmp_path):
    real = tmp_path / "somewhere.sf2"
    real.touch()
    assert render.resolve_sf2(str(real), tmp_path / "elsewhere") == str(real)


# --- the parser -------------------------------------------------------------------------

def test_the_parser_defaults():
    args = render.build_parser("arachno.sf2", "/audio").parse_args([])
    assert (args.sf2, args.output_dir, args.fx) == ("arachno.sf2", "/audio", "dry")
    assert not (args.save_wav or args.no_play or args.normalize or args.stems
                or args.keep_temporary or args.list_soundfonts)
    assert (args.boost_db, args.boost_after_norm) == (None, None)


def test_the_parser_keeps_its_flags_and_forwards_the_rest():
    args, forwarded = render.build_parser(None, "audio").parse_known_args([
        "--save-wav", "--normalize", "--boost-db", "3", "--boost-normalize", "2",
        "--chorus-super", "--stems", "--keys", "C::maj7", "--chorus", "x"])
    assert (args.save_wav, args.normalize, args.stems) == (True, True, True)
    assert (args.boost_db, args.boost_after_norm, args.fx) == ("3", "2", "chorus-super")
    # --chorus is the generator's, not an abbreviation of --chorus-super
    assert forwarded == ["--keys", "C::maj7", "--chorus", "x"]


# --- stem files -------------------------------------------------------------------------

def test_find_stem_midis(tmp_path):
    midi = tmp_path / "song.mid"
    midi.touch()
    assert render.find_stem_midis(str(midi)) == {}
    for name in ("soprano", "bass", "drums", "kazoo"):
        (tmp_path / f"song_{name}.mid").touch()
    assert render.find_stem_midis(str(midi)) == {
        name: str(tmp_path / f"song_{name}.mid") for name in ("soprano", "bass", "drums")}


# --- the pipeline, with subprocess stubbed --------------------------------------------

@pytest.fixture
def commands(monkeypatch):
    """Record every subprocess.run; 'run' a command by creating its last
    argument when that's a .wav (the file the real tool would write)."""
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        if str(cmd[-1]).endswith(".wav"):
            Path(cmd[-1]).touch()
    monkeypatch.setattr(render.subprocess, "run", run)
    return calls


class TestPostProcess:
    def run(self, tmp_path, **opts):
        wav = tmp_path / "take.wav"
        wav.touch()
        settings = dict(normalize=False, boost_db=None, boost_after_norm=None,
                        keep_temporary=False)
        return render.post_process("ff", str(wav), **{**settings, **opts})

    def test_nothing_to_do_keeps_the_wav(self, tmp_path, commands):
        assert self.run(tmp_path) == (str(tmp_path / "take.wav"), [])
        assert commands == []

    def test_normalize_then_boost_chains_and_cleans_up(self, tmp_path, commands):
        final, intermediates = self.run(tmp_path, normalize=True, boost_db="3")
        assert final == str(tmp_path / "take_norm_+3dB.wav")
        assert [c[-1] for c in commands] == [str(tmp_path / "take_norm.wav"), final]
        assert intermediates == [str(tmp_path / "take.wav"), str(tmp_path / "take_norm.wav")]
        assert [p.name for p in tmp_path.iterdir()] == ["take_norm_+3dB.wav"]

    def test_boost_after_normalize_implies_normalize(self, tmp_path, commands):
        final, _ = self.run(tmp_path, boost_after_norm="2")
        assert final == str(tmp_path / "take_norm_+2dB.wav")
        assert "loudnorm=I=-14:TP=-1.0:LRA=11" in commands[0]

    def test_keep_temporary_keeps_the_intermediates(self, tmp_path, commands):
        self.run(tmp_path, normalize=True, keep_temporary=True)
        assert sorted(p.name for p in tmp_path.iterdir()) == ["take.wav", "take_norm.wav"]


class TestMain:
    @pytest.fixture
    def env(self, tmp_path, monkeypatch, commands):
        """main() with a fake generator, fake tools and output under tmp_path."""
        midi = tmp_path / "output" / "midi" / "groove" / "take.mid"
        midi.parent.mkdir(parents=True)
        midi.touch()
        generated = []

        def run_generator(args):
            generated.append(args)
            return str(midi)
        monkeypatch.setattr(render, "run_generator", run_generator)
        monkeypatch.setattr(render, "load_config", lambda: {
            "default_generator_flags": ["--seed", 1]})
        monkeypatch.setattr(render, "find_tool", lambda name: f"/bin/{name}")
        monkeypatch.setattr(render.shutil, "which", lambda name: None)  # no afplay
        monkeypatch.setattr(render, "SCRIPT_DIR", tmp_path)
        monkeypatch.setattr(render, "SOUNDFONTS_DIR", tmp_path / "SoundFonts")

        def main(*argv):
            assert render.main(["--output-dir", str(tmp_path / "audio"), *argv]) == 0
            meta = tmp_path / "output" / "metadata" / "groove" / "take.json"
            return json.loads(meta.read_text())
        main.generated = generated
        main.commands = commands
        main.audio = tmp_path / "audio" / "groove"
        main.midi = midi
        return main

    def test_midi_only_forwards_flags_and_writes_metadata(self, env):
        meta = env("--keys", "C::maj7", "--no-play")
        assert env.generated == [["--keys", "C::maj7", "--seed", "1"]]
        assert env.commands == []
        assert meta["outputs"] == {"final_wav": None, "latest_midi": str(env.midi),
                                   "wav_saved": False, "stem_wavs": {}}
        assert meta["render"]["fx_preset"] == "dry"

    def test_save_wav_renders_normalizes_and_records_it(self, env):
        meta = env("--sf2", "/sf/a.sf2", "--save-wav", "--normalize", "--fx", "lush",
                   "--no-play")
        assert env.generated[0][-2:] == ["--sf2", "/sf/a.sf2"]
        render_cmd, norm_cmd = env.commands
        wav = str(env.audio / "take.wav")
        assert render_cmd == render.fluidsynth_render_cmd(
            "/bin/fluidsynth", render.FX_PRESETS["lush"], wav, "/sf/a.sf2", str(env.midi))
        assert norm_cmd == render.ffmpeg_loudnorm_cmd("/bin/ffmpeg", wav,
                                                      str(env.audio / "take_norm.wav"))
        assert meta["outputs"]["final_wav"] == str(env.audio / "take_norm.wav")
        assert meta["post_processing"]["normalize"] is True

    def test_stems_bounce_raw_wavs(self, env):
        for name in ("bass", "drums"):
            (env.midi.parent / f"take_{name}.mid").touch()
        meta = env("--sf2", "/sf/a.sf2", "--save-wav", "--stems", "--no-play")
        assert "--stems" in env.generated[0]
        assert meta["outputs"]["stem_wavs"] == {
            name: str(env.audio / f"take_{name}.wav") for name in ("bass", "drums")}
        assert len(env.commands) == 3   # the mix and two stems, none post-processed

    def test_save_wav_without_a_soundfont_is_skipped(self, env, capsys):
        assert env("--save-wav", "--no-play")["outputs"]["wav_saved"] is False
        assert "--save-wav needs --sf2" in capsys.readouterr().out

    def test_playback_goes_through_fluidsynth_without_afplay(self, env):
        env("--sf2", "/sf/a.sf2")
        assert env.commands == [["/bin/fluidsynth", "-q", "-i",
                                 *render.FX_PRESETS["dry"], "/sf/a.sf2", str(env.midi)]]

    def test_no_playback_backend_is_reported(self, env, capsys):
        env()
        assert "No playback backend" in capsys.readouterr().out

    @pytest.mark.parametrize("missing, argv, message", [
        ("fluidsynth", ["--sf2", "/sf/a.sf2"], "fluidsynth is not available"),
        ("ffmpeg", ["--normalize"], "ffmpeg is required"),
    ])
    def test_a_missing_tool_exits(self, env, monkeypatch, missing, argv, message):
        monkeypatch.setattr(render, "find_tool",
                            lambda name: None if name == missing else f"/bin/{name}")
        with pytest.raises(SystemExit, match=message):
            env(*argv)
        assert env.generated == []   # before anything is generated

    def test_list_soundfonts(self, env, tmp_path, capsys):
        assert render.main(["--list-soundfonts"]) == 0
        assert "No .sf2 files found" in capsys.readouterr().out
        (tmp_path / "SoundFonts").mkdir()
        (tmp_path / "SoundFonts" / "arachno.sf2").touch()
        assert render.main(["--list-soundfonts"]) == 0
        assert "  arachno.sf2" in capsys.readouterr().out
        assert env.generated == []


# --- the real generator ----------------------------------------------------------------

@pytest.fixture
def slug(request):
    name = "_rtest_" + request.node.name
    folder = mg.MIDI_DIR / name
    shutil.rmtree(folder, ignore_errors=True)
    yield name
    shutil.rmtree(folder, ignore_errors=True)


def test_run_generator_returns_the_midi_it_wrote(slug):
    midi = render.run_generator(["--keys", "C::maj,F::maj", "--seconds", "4",
                                 "--seed", "1", "--no-play", "--out", slug])
    assert Path(midi).parent == mg.MIDI_DIR / slug
    assert Path(midi).suffix == ".mid" and Path(midi).exists()


def test_run_generator_with_stems_writes_sibling_midis(slug):
    midi = render.run_generator(["--keys", "C::maj,F::maj", "--stems", "--seconds", "4",
                                 "--seed", "1", "--no-play", "--out", slug])
    # flat renders have no lead voice; the other five stems all exist
    assert set(render.find_stem_midis(midi)) == {"soprano", "alto", "tenor", "bass", "drums"}


def test_run_generator_exits_when_nothing_was_written():
    with pytest.raises(SystemExit, match="No MIDI produced"):
        render.run_generator(["--keys", "C::bogus", "--no-play"])
