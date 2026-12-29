"""Audio: sound.py's steps (choose a SoundFont, render, normalize, play) and the
generator's --wav, --normalize, --stems and --play. FluidSynth and ffmpeg are stood
in for, except where a test says it needs them; the browser test "a render sounds
like what the instrument plays" compares real audio."""

import json
import sys
import math
import struct
import wave
from pathlib import Path

import pytest

import music_generator as mg
import sound


# --- tools and the default SoundFont ---------------------------------------------

def test_find_tool_falls_back_to_path(monkeypatch):
    monkeypatch.setattr(sound.shutil, "which", lambda name: f"/on/path/{name}")
    assert sound.find_tool("definitely-not-installed-xyz") == "/on/path/definitely-not-installed-xyz"
    monkeypatch.setattr(sound.shutil, "which", lambda name: None)
    assert sound.find_tool("definitely-not-installed-xyz") is None


@pytest.mark.parametrize("version, message", [
    ("2.3.4", "is FluidSynth 2.3.4. Audio needs 2.6.2 or newer"), ("2.6.2", None), ("2.10.0", None)])
def test_an_old_fluidsynth_is_refused(tmp_path, monkeypatch, version, message):
    tool = tmp_path / "fluidsynth"
    tool.write_text(f"#!/bin/sh\necho 'FluidSynth runtime version {version}'\n")
    tool.chmod(0o755)
    monkeypatch.setattr(sound, "find_tool", lambda name: str(tool))
    if message:
        with pytest.raises(SystemExit, match=message):
            sound.find_fluidsynth()
    else:
        assert sound.find_fluidsynth() == str(tool)


def test_missing_tools_say_how_to_get_them(monkeypatch):
    monkeypatch.setattr(sound, "find_tool", lambda name: None)
    with pytest.raises(SystemExit, match="brew install fluidsynth"):
        sound.find_fluidsynth()
    with pytest.raises(SystemExit, match="brew install ffmpeg"):
        sound.find_ffmpeg()


def test_the_default_soundfont_downloads_once_and_is_checked(tmp_path, monkeypatch):
    there = tmp_path / "there"
    there.mkdir()
    (there / "General.sf3").write_bytes(b"a SoundFont")
    monkeypatch.setattr(sound, "FONT", tmp_path / "SoundFonts" / "General.sf3")
    monkeypatch.setattr(sound, "FONT_URL", f"{there.as_uri()}/")
    monkeypatch.setattr(sound, "FONT_SHA256", sound.checksum(there / "General.sf3"))
    assert sound.default_font().read_bytes() == b"a SoundFont"
    (there / "General.sf3").unlink()
    assert sound.default_font() == sound.FONT           # it doesn't ask for it again
    sound.FONT.write_bytes(b"something else")
    with pytest.raises(SystemExit, match="isn't the version"):
        sound.default_font()


# --- choosing a SoundFont -----------------------------------------------------------

@pytest.fixture
def fonts(tmp_path, monkeypatch):
    """A SoundFonts folder with two in it, and a default that needs no download."""
    folder = tmp_path / "SoundFonts"
    folder.mkdir()
    for name in ("zeta.sf2", "arachno.sf2", "general.sf3", "notes.txt"):
        (folder / name).touch()
    monkeypatch.setattr(sound, "SOUNDFONTS_DIR", folder)
    monkeypatch.setattr(sound, "FONT", folder / "default.sf3")
    monkeypatch.setattr(sound, "default_font", lambda: sound.FONT)
    return folder


def test_the_soundfonts_here(fonts):
    assert sound.soundfonts() == ["arachno.sf2", "general.sf3", "zeta.sf2"]


def test_a_soundfont_by_path_or_by_name(fonts, tmp_path):
    elsewhere = tmp_path / "elsewhere.sf2"
    elsewhere.touch()
    assert sound.choose_font(str(elsewhere)) == (elsewhere, None)
    for name in ("arachno", "arachno.sf2"):
        assert sound.choose_font(name) == (fonts / "arachno.sf2", None)
    assert sound.choose_font("general") == (fonts / "general.sf3", None)


def test_the_one_asked_for_then_the_songs_then_the_default(fonts):
    assert sound.choose_font("zeta", "arachno") == (fonts / "zeta.sf2", None)
    assert sound.choose_font(None, "arachno") == (fonts / "arachno.sf2", None)
    assert sound.choose_font(None, None) == (sound.FONT, None)
    assert sound.choose_font(None, "gone") == (
        sound.FONT, "the song's soundfont gone isn't here, using default.sf3.")


def test_a_soundfont_that_isnt_there_is_named_with_those_that_are(fonts):
    with pytest.raises(SystemExit, match=r"There is no SoundFont nope\. In SoundFonts/: "
                                         r"arachno\.sf2, general\.sf3, zeta\.sf2\."):
        sound.choose_font("nope")


def test_fluidsynth_failing_is_said_in_its_own_words(tmp_path, monkeypatch):
    tool = tmp_path / "fluidsynth"
    tool.write_text("#!/bin/sh\necho 'fluidsynth: error: deep detail' >&2\n"
                    "echo \"Parameter 'x.sf2' not a SoundFont\" >&2\nexit 255\n")
    tool.chmod(0o755)
    monkeypatch.setattr(sound, "find_fluidsynth", lambda: str(tool))
    with pytest.raises(SystemExit, match="FluidSynth couldn't play it: Parameter 'x.sf2' not a SoundFont"):
        sound.render_wav("a.mid", tmp_path / "a.wav", "x.sf2")


# --- loudness -------------------------------------------------------------------------

@pytest.mark.parametrize("lufs, peak, gain", [
    (-20.0, -10.0, 6.0),        # up to the target
    (-10.0, -0.5, -4.0),        # or down to it
    (-30.0, -12.0, 11.0),       # as far as the loudest peak allows
    (float("-inf"), float("-inf"), 0.0),
])
def test_normalize_gain(lufs, peak, gain):
    assert sound.normalize_gain(lufs, peak) == gain


def _tone(path, *levels):
    """A WAV of a 440 Hz tone, four seconds at each of ``levels``."""
    rate = 44100
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        for level in levels:
            out.writeframes(b"".join(
                struct.pack("<h", round(32767 * level * math.sin(2 * math.pi * 440 * i / rate)))
                for i in range(4 * rate)))
    return path


def _rms(path):
    """The level of each half of a WAV."""
    with wave.open(str(path), "rb") as wav:
        count = wav.getnframes()
        samples = struct.unpack(f"<{count}h", wav.readframes(count))
    half = count // 2
    return [math.sqrt(sum(s * s for s in part) / half) for part in (samples[:half], samples[half:])]


@pytest.mark.skipif(not sound.find_tool("ffmpeg"), reason="needs ffmpeg")
def test_normalizing_keeps_a_build_and_reaches_the_target(tmp_path):
    wav = _tone(tmp_path / "build.wav", 0.005, 0.05)
    sound.change_volume(wav, sound.normalize_gain(*sound.loudness(wav)))
    quiet, loud = _rms(wav)
    assert loud / quiet == pytest.approx(10, rel=0.02)
    assert sound.loudness(wav)[0] == pytest.approx(sound.TARGET_LUFS, abs=0.2)
    assert [p.name for p in tmp_path.iterdir()] == ["build.wav"]  # in place


# --- the generator's audio --------------------------------------------------------------

@pytest.fixture
def run(tmp_path, monkeypatch):
    """music_generator.main() with stand-ins for FluidSynth and ffmpeg, writing under
    tmp_path. Returns the take's record; ``run.calls`` is what the tools were asked."""
    calls = []
    monkeypatch.setattr(mg, "MIDI_DIR", tmp_path / "midi")
    monkeypatch.setattr(mg, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(sound, "find_fluidsynth", lambda: calls.append("fluidsynth?"))
    monkeypatch.setattr(sound, "find_ffmpeg", lambda: calls.append("ffmpeg?"))
    monkeypatch.setattr(sound, "choose_font", lambda asked, own: (
        Path(asked or own or "default.sf3"), "the song's soundfont x isn't here" if own == "x" else None))
    monkeypatch.setattr(sound, "render_wav", lambda midi, wav, font: (
        calls.append(("render", Path(midi).name, Path(wav).name, str(font))), Path(wav).touch()))
    monkeypatch.setattr(sound, "loudness", lambda wav: (-20.0, -10.0))  # 6 dB under the target
    monkeypatch.setattr(sound, "change_volume", lambda wav, db: calls.append(("volume", Path(wav).name, db)))
    monkeypatch.setattr(sound, "play", lambda midi, font: calls.append(("play", str(font))))

    def main(*argv):
        monkeypatch.setattr(sys, "argv", ["music_generator.py", "--keys", "C::maj7", "--seconds", "2",
                                             "--seed", "1", "--out", "take", *argv])
        mg.main()
        record, = (tmp_path / "midi" / "take").glob("*.args.json")
        return json.loads(record.read_text())
    main.calls = calls
    main.audio = tmp_path / "audio" / "take"
    return main


def test_without_audio_flags_no_tool_is_asked_for(run):
    assert "audio" not in run()
    assert run.calls == []


def test_wav_is_written_beside_the_take_normalized_and_recorded(run):
    record = run("--wav")
    take = Path(record["midi"]).stem
    assert run.calls == ["fluidsynth?", "ffmpeg?", ("render", f"{take}.mid", f"{take}.wav", "default.sf3"),
                         ("volume", f"{take}.wav", 6.0)]
    assert record["audio"] == {"wav": [str(run.audio / f"{take}.wav")], "soundfont": "default.sf3",
                               "normalized_db": 6.0}
    assert (run.audio / f"{take}.wav").is_file()


def test_no_normalize_keeps_the_instruments_level_and_needs_no_ffmpeg(run):
    record = run("--wav", "--no-normalize")
    take = Path(record["midi"]).stem
    assert run.calls == ["fluidsynth?", ("render", f"{take}.mid", f"{take}.wav", "default.sf3")]
    assert record["audio"] == {"wav": [str(run.audio / f"{take}.wav")], "soundfont": "default.sf3"}


def test_normalize_alone_writes_no_audio_it_is_the_default(run):
    assert "audio" not in run("--normalize")
    assert run.calls == []


def test_normalizing_gives_the_stems_the_mixs_change(run):
    record = run("--wav", "--stems", "--sf2", "mine.sf2")
    wavs = [Path(w).name for w in record["audio"]["wav"]]
    assert len(wavs) > 2 and wavs[0] == Path(record["midi"]).with_suffix(".wav").name
    assert [c for c in run.calls if c[0] == "volume"] == [("volume", w, 6.0) for w in wavs]
    assert record["audio"]["normalized_db"] == 6.0
    assert record["audio"]["soundfont"] == "mine.sf2"


@pytest.mark.parametrize("argv, files, line", [
    # The mix and four voices, no drums: five WAVs of a two-second take.
    (["--wav", "--stems"], 5, "Rendering 5 WAV files, about 2 MB."),
    (["--wav"], 1, "Rendering 1 WAV file, about 1 MB."),
])
def test_it_says_how_much_audio_it_is_about_to_write(run, capsys, monkeypatch, argv, files, line):
    said = []
    monkeypatch.setattr(sound, "render_wav", lambda midi, wav, font: (
        said.append(capsys.readouterr().out), Path(wav).touch()))
    record = run(*argv)
    assert len(record["audio"]["wav"]) == files
    assert said[0].splitlines()[-1] == line  # before the first one renders


def test_a_missing_tool_stops_it_before_anything_is_written(run, tmp_path, monkeypatch):
    monkeypatch.setattr(sound, "find_ffmpeg", lambda: (_ for _ in ()).throw(SystemExit("no ffmpeg")))
    with pytest.raises(SystemExit, match="no ffmpeg"):
        run("--wav")
    assert not (tmp_path / "midi").exists()


def test_play_plays_the_take_with_the_soundfont(run):
    assert "audio" not in run("--play", "--sf2", "mine.sf2")
    assert run.calls == ["fluidsynth?", ("play", "mine.sf2")]


def test_a_songs_own_soundfont_and_a_warning_when_it_isnt_here(run, tmp_path, monkeypatch, caplog):
    song = tmp_path / "s.yml"
    song.write_text("soundfont: x\nsections:\n  - name: A\n    keys: C::maj7\n    beats: 4\n")
    monkeypatch.setattr(sys, "argv", ["music_generator.py", "--song", str(song), "--wav"])
    mg.main()
    render, = [c for c in run.calls if c[0] == "render"]
    assert render[3] == "x"
    assert "WARNING: the song's soundfont x isn't here" in caplog.text
